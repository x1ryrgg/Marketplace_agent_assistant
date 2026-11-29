from fastapi import Depends, HTTPException, Path, status

from backend.api.crud.user import get_user_by_id
from backend.core.models import User
from backend.core.database import AsyncSession, get_db
from backend.core.permissions import UserChecker

async def get_user_or_404(
    user_id: int = Path(..., ge=1),
    db: AsyncSession = Depends(get_db),
) -> User:
    user = await get_user_by_id(user_id=user_id, db=db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return user


async def get_current_user_or_404(user: User = Depends(UserChecker()),) -> User:
    """ Обёртка, если нужен сам User как зависимость."""
    return user