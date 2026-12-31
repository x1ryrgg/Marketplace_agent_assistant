import asyncio
import json

from qdrant_client import AsyncQdrantClient
from redis import asyncio as aioredis

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.agent.clients.model import create_llm_model
from backend.agent.locks import release_conversation_lock, acquire_conversation_lock
from backend.agent.rag.clients import EmbeddingClient
from backend.agent.rag.dependencies import get_active_collection_name
from backend.agent.rag.repositories import QdrantRepository
from backend.agent.graph.state import AgentContext
from backend.agent.rag.services import RAGService, ContextBuilder
from backend.agent.services.streaming import stream_agent
from backend.agent.services.thread_repair import rollback_request
from backend.agent.tools.registy import get_tools
from backend.api.crud.chat_requst import finish_chat_request, fail_chat_request, get_expired_chat_requests_ids, \
    claim_expired_chat_request
from backend.agent.graph.builder import build_graph
from backend.api.schemas.chat import MessageResponse
from backend.core.config import agent_settings
from celery import shared_task

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.core.logging_settings import logger
from backend.core.models import ChatRequestStatus, ChatRequest
from backend.core.worker_db import make_engine_and_sessions
from backend.agent.constants import MAX_ATTEMPTS, STREAM_KEY, STREAM_TTL, GENERATION_TIMEOUT


@shared_task(
    name="chat.generate_reply",
    acks_late=True,
    reject_on_worker_lost=True,
    time_limit=180,          # жёсткий предел < PROCESSING_LEASE (300 с)
)
def generate_reply(chat_request_id: int) -> None:
    asyncio.run(_generate(chat_request_id))


async def _generate(chat_request_id: int) -> None:
    engine, session_factory = make_engine_and_sessions()
    redis = aioredis.from_url(agent_settings.REDIS_STREAMS_URL, decode_responses=True)

    qdrant_client = AsyncQdrantClient(
        url=agent_settings.QDRANT_DB_URL
    )

    embedding_client = EmbeddingClient(
        api_key=agent_settings.YANDEX_API_KEY,
        folder_id=agent_settings.YANDEX_FOLDER_ID,
    )

    try:
        async with session_factory() as session:
            collection_name = await get_active_collection_name(session)

        qdrant_repository = QdrantRepository(
            qdrant_client=qdrant_client,
            embedding_client=embedding_client,
            collection_name=collection_name,
        )

        rag_service = RAGService(
            qdrant_repository=qdrant_repository,
            context_builder=ContextBuilder(),
        )

        agent_context = AgentContext(
            session_factory=session_factory,
            rag_service=rag_service,
        )

        await _generate_inner(chat_request_id, engine, session_factory, redis, agent_context)
    finally:
        await embedding_client.close()
        await qdrant_client.close()
        await redis.aclose()
        await engine.dispose()


async def _generate_inner(
        chat_request_id,
        engine,
        session_factory,
        redis,
        context: AgentContext
) -> None:
    stream_key = STREAM_KEY.format(chat_request_id)

    async def emit(event: str, data: dict) -> None:
        await redis.xadd(
            stream_key,
            {"event": event, "data": json.dumps(data, ensure_ascii=False)},
        )

    async with session_factory() as db:
        chat_request = (
            await db.execute(
                select(ChatRequest)
                .options(selectinload(ChatRequest.user_message))
                .where(ChatRequest.id == chat_request_id)
            )
        ).scalar_one_or_none()

    # Дубликат доставки или запрос уже обработан.
    if chat_request is None or chat_request.status != ChatRequestStatus.PROCESSING:
        return

    conversation_id = chat_request.conversation_id
    content = chat_request.user_message.content
    attempts = chat_request.attempts

    lock = await acquire_conversation_lock(engine=engine, conversation_id=conversation_id)
    if lock is None:
        return  # этот запрос уже исполняется другим воркером

    async with session_factory() as db:
        tools = await get_tools(db)

    llm_model = create_llm_model()

    try:
        async with AsyncPostgresSaver.from_conn_string(
            agent_settings.DATABASE_LANGGRAPH_URL
        ) as checkpointer:
            graph = build_graph(
                checkpointer=checkpointer,
                tools=tools,
                llm_model=llm_model,
            )

            final: tuple[str, dict]
            failed = True
            try:
                # Хвост предыдущей (упавшей) попытки, если он есть.
                await rollback_request(graph, conversation_id, chat_request_id)

                if attempts > MAX_ATTEMPTS:
                    raise RuntimeError(f"Too many attempts: {attempts}")

                # Клиент по этому событию сбрасывает накопленный текст.
                await emit("start", {})

                full_response = ""
                async with asyncio.timeout(GENERATION_TIMEOUT):
                    async for token in stream_agent(
                        graph=graph,
                        conversation_id=conversation_id,
                        request_id=chat_request_id,
                        message=content,
                        context=context,
                    ):
                        full_response += token
                        await emit("token", {"content": token})

                if not full_response.strip():
                    raise RuntimeError("AI agent returned an empty response")

                async with session_factory() as db:
                    assistant_message = await finish_chat_request(
                        chat_request_id=chat_request_id, content=full_response, db=db,
                    )
                    response = MessageResponse.model_validate(assistant_message)

                failed = False
                final = (
                    "done",
                    {
                        "conversation_id": conversation_id,
                        "message": response.model_dump(mode="json"),
                    },
                )

            except Exception:
                logger.exception("Generation failed. chat_request_id=%s", chat_request_id)
                final = ("error", {"detail": "AI agent is temporarily unavailable."})

            if failed:
                try:
                    await rollback_request(graph, conversation_id, chat_request_id)
                except Exception:
                    logger.exception("Rollback failed. chat_request_id=%s", chat_request_id)
                async with session_factory() as db:
                    await fail_chat_request(chat_request_id=chat_request_id, db=db)

            await emit(*final)
            await redis.expire(stream_key, STREAM_TTL)
    finally:
        await release_conversation_lock(lock, conversation_id)
        await llm_model.root_async_client.close()


@shared_task(name="chat.recover_stuck")
def recover_stuck_scheduler() -> int:
    return asyncio.run(_recover_stuck())


async def _recover_stuck() -> int:
    engine, session_factory = make_engine_and_sessions()
    try:
        async with session_factory() as db:
            ids = await get_expired_chat_requests_ids(db=db)

        restarted = 0
        for request_id in ids:
            async with session_factory() as db:
                attempts = await claim_expired_chat_request(
                    chat_request_id=request_id, db=db,
                )
            if attempts is not None:  # None: запрос уже забрал другой
                generate_reply.delay(request_id)
                restarted += 1
        return restarted
    finally:
        await engine.dispose()


if __name__ == "__main__":
    from backend.core.celery_app import app

    print(app.conf.broker_url)