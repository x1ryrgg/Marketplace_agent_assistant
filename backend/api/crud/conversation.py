from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from fastapi import HTTPException, status

from backend.core.models import Conversation
from backend.api.schemas.chat import ConversationRequest, ConversationUpdateRequest
from backend.api.dependencies.chat import check_count_user_conversations


async def create_conversation(
        conversation_in: ConversationRequest,
        user_id: int,
        db: AsyncSession) -> Conversation:
    try:
        await check_count_user_conversations(user_id=user_id, db=db)

        conversation = Conversation(user_id=user_id,
                                title=conversation_in.title or "New chat"
                                )

        db.add(conversation)

        await db.commit()
        await db.refresh(conversation)

        return conversation

    except Exception:
        await db.rollback()
        raise

    return conversation


async def get_user_conversations(user_id: int, db: AsyncSession,) -> list[Conversation]:
    query = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )

    return list(query.scalars().all())


async def get_all_conversations(db: AsyncSession,) -> list[Conversation]:
    query = await db.execute(
        select(Conversation)
        .order_by(Conversation.updated_at.desc())
    )

    return list(query.scalars().all())


async def get_conversation(conversation_id: int, user_id: int,
                           db: AsyncSession, is_admin: bool = False) -> Conversation:
    query = select(Conversation).where(
        Conversation.id == conversation_id
    )

    if not is_admin:
        query = query.where(Conversation.user_id == user_id)

    query = query.options(
        selectinload(Conversation.messages)
    )

    result = await db.execute(query)
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    return conversation


async def delete_conversation(
    conversation_id: int,
    user_id: int,
    db: AsyncSession,
    is_admin: bool = False,
) -> None:

    query = select(Conversation).where(
        Conversation.id == conversation_id
    )

    if not is_admin:
        query = query.where(Conversation.user_id == user_id)

    result = await db.execute(query)
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    try:
        await db.delete(conversation)
        await db.commit()
    except Exception:
        await db.rollback()
        raise


async def update_conversation(
    conversation_id: int,
    user_id: int,
    conversation_in: ConversationUpdateRequest,
    db: AsyncSession,
    is_admin: bool = False,
) -> Conversation:

    query = select(Conversation).where(
        Conversation.id == conversation_id
    )

    if not is_admin:
        query = query.where(Conversation.user_id == user_id)

    result = await db.execute(query)
    conversation = result.scalar_one_or_none()

    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    conversation.title = conversation_in.title

    await db.commit()
    await db.refresh(conversation)

    return conversation



