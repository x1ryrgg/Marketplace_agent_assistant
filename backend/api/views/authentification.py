from sqlalchemy.ext.asyncio.session import AsyncSession
from fastapi import APIRouter, status, Depends

from backend.api.schemas.user import UserCreate, UserResponse, UserLogin, UserUpdate
from backend.api.schemas.token import TokenResponse, TokenPayload, RefreshTokenRequest
from backend.core.models import User
from backend.core.database import get_db
from backend.api.dependencies.authentification import authenticate_user, refresh_token_verification

from backend.api.dependencies.authentification import create_user
from backend.core.security import create_access_token, create_refresh_token

router = APIRouter(prefix="/authentication", tags=["authentication"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_view(user: UserCreate, db: AsyncSession = Depends(get_db)):
    return await create_user(user_in=user, db=db)


@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def login_view(user: User = Depends(authenticate_user)):
    """Вход — возвращает access и refresh токены."""
    access_token = create_access_token(data={"sub": user.username, "user_id": user.id})
    refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/refresh/", response_model=TokenResponse)
async def refresh_access_token(user: User = Depends(refresh_token_verification)):
    """Обновление access токена через refresh токен."""
    access_token = create_access_token(data={"sub": user.username, "user_id": user.id})
    refresh_token = create_refresh_token(
        data={"sub": user.username, "user_id": user.id}
    )

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


@router.post("/logout/")
async def logout_user():
    """Выход — клиент должен удалить токены."""
    return {"message": "Logout successful"}
