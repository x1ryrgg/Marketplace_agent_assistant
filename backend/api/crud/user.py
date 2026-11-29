from typing import List, Annotated

import pytz

from starlette import status
from starlette.exceptions import HTTPException

from fastapi import Path

from sqlalchemy.sql import select

from backend.core.database import AsyncSession
from backend.core.models import User
from backend.api.schemas.user import UserUpdate
from backend.core.security import hash_password

from backend.core.logging_settings import logger


async def get_user_by_id(user_id: int, db: AsyncSession) -> User:
    """Возвращает User или None — без HTTP-исключений."""
    return await db.get(User, user_id)


async def get_user_by_username(username: str, db: AsyncSession) -> User | None:
    result = await db.execute(select(User).where(User.username == username))
    return result.scalar_one_or_none()


async def get_all_active_users(db: AsyncSession) -> List[User]:
    result = await db.execute(
        select(User).where(User.is_active == True).order_by(User.id.desc())
    )
    return list(result.scalars().all())


async def delete_user(user: User, db: AsyncSession) -> bool:
    """Удаление пользователя"""

    await db.delete(user)
    await db.commit()
    logger.info(f"[delete_user] User #{user.id} deleted")
    return True


async def update_user(user: User, user_in: UserUpdate, db: AsyncSession) -> User:
    """ Обновление пользователя """

    user_data = user_in.model_dump(exclude_unset=True)

    for field in User.UNIQUE_FIELDS:
        if field in user_data:
            existing = await db.execute(
                select(User).where(
                    getattr(User, field) == user_data[field],
                    User.id != user.id
                )
            )
            if existing.scalar_one_or_none():
                raise HTTPException(400, f"{field.capitalize()} already taken")

    for field, value in user_data.items():
        if field == "password":
            value = hash_password(value)
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)
    return user