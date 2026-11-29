from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Message, MessageRole


async def create_message(conversation_id: int, role: MessageRole, content: str,
                         db: AsyncSession) -> Message:
    try:
        message = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
        )

        db.add(message)
        await db.commit()
        await db.refresh(message)

        return message

    except Exception:
        await db.rollback()
        raise