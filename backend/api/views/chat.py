import asyncio
import json
from collections.abc import AsyncIterator
from redis import Redis

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.services.ainvoke import invoke_agent
from backend.agent.services.streaming import stream_agent, read_stream
from backend.agent.tasks import generate_reply
from backend.api.crud.message import create_message
from backend.api.dependencies.chat import get_agent_graph, get_redis
from backend.api.schemas.chat import (ConversationRequest, DetailConversationResponse,
                                      ConversationResponse, ConversationUpdateRequest, SendMessageResponse,
                                      SendMessageRequest, MessageResponse)
from backend.core.database import get_db, engine, async_session_maker
from backend.agent.locks import release_conversation_lock, acquire_conversation_lock
from backend.core import UserChecker
from backend.core.logging_settings import logger
from backend.core.models import User, MessageRole, Message, ChatRequestStatus
from backend.api.crud.conversation import (create_conversation,
                                           get_user_conversations,
                                           get_all_conversations,
                                            get_conversation,
                                           delete_conversation,
                                           update_conversation)
from backend.api.crud.chat_requst import (get_chat_request, create_chat_request,
                                          fail_chat_request, finish_chat_request)


router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation_view(
    conversation_in: ConversationRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    return await create_conversation(conversation_in=conversation_in, user_id=user.id, db=db)


@router.get("/all", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK)
async def get_all_conversations_view(
        user: User = Depends(UserChecker(True)),
        db: AsyncSession = Depends(get_db),
):
    return await get_all_conversations(db=db)


@router.get("/", response_model=list[ConversationResponse], status_code=status.HTTP_200_OK)
async def get_user_conversations_view(
        user: User = Depends(UserChecker()),
        db: AsyncSession = Depends(get_db),
):
    return await get_user_conversations(user_id=user.id, db=db)


@router.get("/{conversation_id}", response_model=DetailConversationResponse, status_code=status.HTTP_200_OK)
async def get_conversation_view(
        conversation_id: int,
        user: User = Depends(UserChecker()),
        db: AsyncSession = Depends(get_db),
):
    return await get_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation_view(
    conversation_id: int,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    await delete_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )


@router.patch("/{conversation_id}", response_model=ConversationResponse, status_code=status.HTTP_200_OK)
async def update_conversation_view(
    conversation_id: int,
    conversation_in: ConversationUpdateRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
):
    return await update_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        conversation_in=conversation_in,
        db=db,
        is_admin=user.is_admin,
    )


@router.post("/{conversation_id}/messages", response_model=SendMessageResponse, status_code=status.HTTP_200_OK)
async def send_message_view(
    conversation_id: int,
    message_in: SendMessageRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
    graph: CompiledStateGraph = Depends(get_agent_graph),
):
    # 1. Проверяем принадлежность диалога пользователю.
    conversation = await get_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )

    # 2. Получаем Advisory Lock.
    lock_connection = await acquire_conversation_lock(
        engine=engine,
        conversation_id=conversation_id,
    )
    if lock_connection is None:
        raise HTTPException(
            status_code=409,
            detail="This conversation is already processing a message.",
        )

    conversation.updated_at = func.now()

    chat_request = await create_chat_request(
        conversation_id=conversation_id,
        request_id=message_in.request_id,
        content=message_in.content,
        db=db
    )

    try:
        assistant_content = await invoke_agent(
            graph=graph,
            conversation_id=conversation_id,
            message=message_in.content,
            session_factory=async_session_maker,
        )

    except Exception:
        logger.exception(
            "AI agent execution failed. conversation_id=%s",
            conversation_id,
        )

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI agent is temporarily unavailable.",
        )

    assistant_message = await finish_chat_request(
        chat_request_id=chat_request.id,
        content=assistant_content,
        db=db,
    )

    await release_conversation_lock(
        connection=lock_connection,
        conversation_id=conversation_id,
    )

    return SendMessageResponse(
        conversation_id=conversation_id,
        message=MessageResponse.model_validate(assistant_message),
    )


def sse_event(event: str, data: dict) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )

@router.post("/{conversation_id}/messages/stream")
async def stream_message_view(
    conversation_id: int,
    message_in: SendMessageRequest,
    user: User = Depends(UserChecker()),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    # 1. Проверка принадлежности диалога
    conversation = await get_conversation(
        conversation_id=conversation_id,
        user_id=user.id,
        db=db,
        is_admin=user.is_admin,
    )
    # 2. Идемпотентность
    existing = await get_chat_request(
        conversation_id=conversation_id,
        request_id=message_in.request_id,
        db=db,
    )

    if existing:
        if existing.user_message.content.strip() != message_in.content.strip():
            raise HTTPException(
                status_code=409,
                detail="request_id was already used with different content."
            )

        if existing.status == ChatRequestStatus.COMPLETED:
            assistant_message = await db.get(Message, existing.assistant_message_id)
            if assistant_message is None:
                raise HTTPException(
                    status_code=500,
                    detail="Completed request has no assistant message."
                )
            response = MessageResponse.model_validate(assistant_message)

            async def replay() -> AsyncIterator[str]:
                yield sse_event("token", {"content": assistant_message.content})
                yield sse_event("done", {
                    "conversation_id": conversation_id,
                    "message": response.model_dump(mode="json"),
                })

            return StreamingResponse(replay(),
                                     media_type="text/event-stream",
                                     headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

        if existing.status == ChatRequestStatus.PROCESSING:
            # Клиент переподключился: читаем тот же стрим с начала.
            return StreamingResponse(
                read_stream(redis, existing.id),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        raise HTTPException(
            status_code=409,
            detail="This request failed. Please create a new request_id."
        )

    # 3. Новый запрос.
    conversation.updated_at = func.now()
    try:
        chat_request = await create_chat_request(
            conversation_id=conversation_id,
            request_id=message_in.request_id,
            content=message_in.content,
            db=db,
        )
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This conversation is already processing a message.",
        )

    chat_request_id = chat_request.id
    await db.close()  # отдаём соединение пулу до долгого стриминга

    try:
        generate_reply.delay(chat_request_id)
    except Exception:
        logger.exception("Failed to enqueue chat request %s", chat_request_id)
        async with async_session_maker() as session:
            await fail_chat_request(chat_request_id=chat_request_id, db=session)
        raise HTTPException(status_code=503, detail="Queue is unavailable.")

    return StreamingResponse(
        read_stream(redis, chat_request_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )



