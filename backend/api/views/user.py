from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from backend.api.crud.user import get_user_by_id, get_all_active_users, update_user, delete_user
from backend.api.dependencies.user import get_user_or_404
from backend.api.schemas.user import UserResponse, UserUpdate
from backend.core.models import User
from backend.core import UserChecker
from backend.core.database import AsyncSession, get_db



router = APIRouter(prefix="/user", tags=["user"])


@router.get("/", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def user_info_view(user: User = Depends(UserChecker())):
    return user


@router.get("/all", response_model=List[UserResponse], status_code=status.HTTP_200_OK)
async def get_all_users_view(
    _: User = Depends(UserChecker(True)),
    db: AsyncSession = Depends(get_db),
):
    return await get_all_active_users(db=db)


@router.get("/all/{user_id}", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def get_user_by_id_view(_: User = Depends(UserChecker(True)),
                              user: User = Depends(get_user_or_404)):
    return user


@router.patch("/", response_model=UserResponse, status_code=status.HTTP_200_OK)
async def patch_user_view(update_columns: UserUpdate,
                          user: User = Depends(UserChecker()),
                          db: AsyncSession = Depends(get_db)):
    return await update_user(
        user=user,
        user_in=update_columns,
        db=db
    )


@router.delete("/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user_view(user: User = Depends(UserChecker()), db: AsyncSession = Depends(get_db)):
    return await delete_user(user=user, db=db)