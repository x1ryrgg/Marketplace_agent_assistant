import asyncio

from backend.api.crud.chat_requst import get_expired_chat_requests
from backend.agent.recovery import recover_chat_request
from backend.agent.graph.builder import build_graph
from backend.core.config import agent_settings
from backend.core.celery_app import app
from backend.core.database import engine

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver


async def _recover_chat_request_async(
    chat_request_id: int,
) -> bool:
    try:
        async with AsyncPostgresSaver.from_conn_string(
                agent_settings.DATABASE_LANGGRAPH_URL,
        ) as checkpointer:
            graph = build_graph(checkpointer=checkpointer)

            return await recover_chat_request(
                chat_request_id=chat_request_id,
                graph=graph,
            )
    finally:
        await engine.dispose()


async def get_expired_chat_request_ids_async() -> list[int]:
    try:
        chat_requests = await get_expired_chat_requests()

        return [chat_request.id for chat_request in chat_requests]
    finally:
        await engine.dispose()


@app.task(name="marketplace_agent.recover_chat_request")
def recover_chat_request_task(chat_request_id: int) -> bool:
    return asyncio.run(
        _recover_chat_request_async(chat_request_id),
        loop_factory=asyncio.SelectorEventLoop,
    )

@app.task(name="marketplace_agent.enqueue_expired_chat_requests")
def enqueue_expired_chat_requests():
    chat_request_ids = asyncio.run(
        get_expired_chat_request_ids_async()
    )

    for chat_request_id in chat_request_ids:
        recover_chat_request_task.delay(chat_request_id)