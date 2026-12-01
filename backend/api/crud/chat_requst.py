from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import ChatRequest, ChatRequestStatus,Message, MessageRole


async def get_chat_request(
    conversation_id: int,
    request_id: UUID,
    db: AsyncSession,
) -> ChatRequest | None:
    result = await db.execute(
        select(ChatRequest).where(
            ChatRequest.conversation_id == conversation_id,
            ChatRequest.request_id == request_id,
        )
    )
    return result.scalar_one_or_none()


async def create_chat_request(
    conversation_id: int,
    request_id: UUID,
    content: str,
    db: AsyncSession,
) -> ChatRequest:
    try:
        user_message = Message(
            conversation_id=conversation_id,
            role=MessageRole.USER,
            content=content,
        )

        db.add(user_message)
        await db.flush()

        chat_request = ChatRequest(
            conversation_id=conversation_id,
            request_id=request_id,
            status=ChatRequestStatus.PROCESSING,
            user_message_id=user_message.id,
        )

        db.add(chat_request)
        await db.commit()
        await db.refresh(chat_request)

        return chat_request

    except Exception:
        await db.rollback()
        raise


async def fail_chat_request(
    chat_request_id: int,
    db: AsyncSession,
) -> None:
    try:
        result = await db.execute(
            select(ChatRequest).where(
                ChatRequest.id == chat_request_id
            )
        )
        chat_request = result.scalar_one_or_none()

        if chat_request and chat_request.status == ChatRequestStatus.PROCESSING:
            chat_request.status = ChatRequestStatus.FAILED
            await db.commit()

    except Exception:
        await db.rollback()
        raise


async def finish_chat_request(
    chat_request_id: int,
    content: str,
    db: AsyncSession,
) -> Message:
    try:
        result = await db.execute(
            select(ChatRequest).where(
                ChatRequest.id == chat_request_id
            )
        )
        chat_request = result.scalar_one()

        assistant_message = Message(
            conversation_id=chat_request.conversation_id,
            role=MessageRole.ASSISTANT,
            content=content,
        )

        db.add(assistant_message)
        await db.flush()

        chat_request.assistant_message_id = assistant_message.id
        chat_request.status = ChatRequestStatus.COMPLETED

        await db.commit()
        await db.refresh(assistant_message)

        return assistant_message

    except Exception:
        await db.rollback()
        raise

