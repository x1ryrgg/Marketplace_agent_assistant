import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.agent.services.ainvoke import invoke_agent
from backend.agent.services.streaming import stream_agent
from backend.api.crud.message import create_message
from backend.api.dependencies.chat import get_agent_graph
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

    chat_request = None

    try:
        # 3. Проверяем, не обрабатывался ли такой request_id.
        existing_request = await get_chat_request(
            conversation_id=conversation_id,
            request_id=message_in.request_id,
            db=db,
        )

        if existing_request:
            # Запрещаем использовать один UUID с разными сообщениями.
            if existing_request.user_message.content.strip() != message_in.content.strip():
                raise HTTPException(
                    status_code=409,
                    detail="request_id was already used with different content.",
                )

            # Запрос уже успешно выполнен.
            if existing_request.status == ChatRequestStatus.COMPLETED:
                assistant_message = await db.get(
                    Message,
                    existing_request.assistant_message_id,
                )

                if assistant_message is None:
                    raise HTTPException(
                        status_code=500,
                        detail="Completed request has no assistant message.",
                    )

                response = MessageResponse.model_validate(
                    assistant_message
                )

                # Освобождаем блокировку до возврата StreamingResponse.
                await release_conversation_lock(
                    lock_connection,
                    conversation_id,
                )
                lock_connection = None

                async def replay_stream() -> AsyncIterator[str]:
                    # Возвращаем сохранённый ответ без повторного вызова агента.
                    yield sse_event(
                        "token",
                        {"content": assistant_message.content},
                    )

                    yield sse_event(
                        "done",
                        {
                            "conversation_id": conversation_id,
                            "message": response.model_dump(mode="json"),
                        },
                    )

                return StreamingResponse(
                    replay_stream(),
                    media_type="text/event-stream",
                    headers={
                        "Cache-Control": "no-cache",
                        "X-Accel-Buffering": "no",
                    },
                )

            # Запрос ещё обрабатывается.
            if existing_request.status == ChatRequestStatus.PROCESSING:
                raise HTTPException(
                    status_code=409,
                    detail="This request is already being processed.",
                )

            # Запрос завершился ошибкой.
            if existing_request.status == ChatRequestStatus.FAILED:
                raise HTTPException(
                    status_code=409,
                    detail="This request failed. Please create a new request_id.",
                )

            raise HTTPException(
                status_code=409,
                detail="Unknown request status.",
            )

        # 4. Регистрируем новый запрос и сохраняем сообщение пользователя.
        # Обе записи должны создаваться в одной транзакции.
        conversation.updated_at = func.now()

        chat_request = await create_chat_request(
            conversation_id=conversation_id,
            request_id=message_in.request_id,
            content=message_in.content,
            db=db,
        )

    except Exception:
        await db.rollback()

        if lock_connection is not None:
            await release_conversation_lock(
                lock_connection,
                conversation_id,
            )

        raise

    # Сохраняем ID для использования внутри генератора.
    chat_request_id = chat_request.id

    # 5. Запускаем потоковую генерацию.
    async def event_stream() -> AsyncIterator[str]:
        full_response = ""

        try:
            async for token in stream_agent(
                graph=graph,
                conversation_id=conversation_id,
                request_id=chat_request_id,
                message=message_in.content,
                session_factory=async_session_maker,
            ):
                full_response += token

                yield sse_event(
                    "token",
                    {"content": token},
                )

            if not full_response.strip():
                raise RuntimeError(
                    "AI agent returned an empty response"
                )

            # 6. Сохраняем ответ и завершаем ChatRequest
            # одной транзакцией.
            async with async_session_maker() as session:
                assistant_message = await finish_chat_request(
                    chat_request_id=chat_request_id,
                    content=full_response,
                    db=session,
                )

                response = MessageResponse.model_validate(
                    assistant_message
                )

            yield sse_event(
                "done",
                {
                    "conversation_id": conversation_id,
                    "message": response.model_dump(mode="json"),
                },
            )

        except asyncio.CancelledError:
            # Клиент отключился или генерация была отменена.
            async with async_session_maker() as session:
                await fail_chat_request(
                    chat_request_id=chat_request_id,
                    db=session,
                )

            raise

        except Exception:
            logger.exception(f"Streaming error. "
                             f"conversation_id={conversation_id}, request_id={message_in.request_id}")

            try:
                async with async_session_maker() as session:
                    await fail_chat_request(
                        chat_request_id=chat_request_id,
                        db=session,
                    )
            except Exception:
                logger.exception(f"Failed to update ChatRequest status. id={chat_request_id}")

            yield sse_event(
                "error",
                {
                    "detail": "AI agent is temporarily unavailable.",
                },
            )

        finally:
            # 7. Освобождаем Advisory Lock.
            await release_conversation_lock(
                lock_connection,
                conversation_id,
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )



