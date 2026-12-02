from uuid import UUID
from datetime import datetime, timedelta, UTC

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.models import ChatRequest, ChatRequestStatus,Message, MessageRole

from backend.core.database import async_session_maker

PROCESSING_LEASE = timedelta(minutes=5)

RECOVERY_LEASE = timedelta(minutes=5)


async def get_chat_request(conversation_id: int, request_id: UUID, db: AsyncSession,) -> ChatRequest | None:
    result = await db.execute(
        select(ChatRequest).where(
            ChatRequest.conversation_id == conversation_id,
            ChatRequest.request_id == request_id,
        )
    )
    return result.scalar_one_or_none()


async def create_chat_request(conversation_id: int, request_id: UUID, content: str, db: AsyncSession) -> ChatRequest:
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
            processing_until=datetime.now(UTC) + PROCESSING_LEASE,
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
            chat_request.processing_until = None
            await db.commit()

    except Exception:
        await db.rollback()
        raise


async def finish_chat_request(chat_request_id: int, content: str, db: AsyncSession) -> Message:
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
        chat_request.processing_until = None

        await db.commit()
        await db.refresh(assistant_message)

        return assistant_message

    except Exception:
        await db.rollback()
        raise


async def get_expired_chat_requests(limit: int = 50) -> list[ChatRequest]:
    async with async_session_maker() as db:
        stmt = (
            select(ChatRequest)
            .where(
                ChatRequest.status == "processing",
                ChatRequest.processing_until.is_not(None),
                ChatRequest.processing_until < func.now(),
            )
            .order_by(ChatRequest.processing_until)
            .limit(limit)
        )

        result = await db.execute(stmt)

        return list(result.scalars().all())


async def claim_expired_chat_request(
    chat_request_id: int,
    db: AsyncSession,
) -> bool:
    """ атомарно захватывает просроченную заявку """
    processing_until = datetime.now(UTC) + RECOVERY_LEASE

    stmt = (
        update(ChatRequest)
        .where(
            ChatRequest.id == chat_request_id,
            ChatRequest.status == "processing",
            ChatRequest.processing_until.is_not(None),
            ChatRequest.processing_until < func.now(),
        )
        .values(processing_until=processing_until)
    )

    result = await db.execute(stmt)
    await db.commit()

    return result.rowcount == 1


if __name__ == "__main__":
    import asyncio

    async def main():
        results = await get_expired_chat_requests()

        for r in results:
            print(f"id={r.id}, status={r.status}, processing_until={r.processing_until}, conversation_id={r.conversation_id}")

    asyncio.run(main())