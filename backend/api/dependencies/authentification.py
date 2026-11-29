from backend.api.crud.user import get_user_by_username
from backend.api.schemas.token import RefreshTokenRequest
from backend.api.schemas.user import UserCreate, UserLogin
from backend.core.models.user import User
from backend.core.database import AsyncSession, get_db

from sqlalchemy.sql import select
from fastapi import HTTPException, status, Depends

from backend.core.security import hash_password, verify_password, decode_token
from backend.core.logging_settings import logger


async def create_user(user_in: UserCreate, db: AsyncSession) -> User:
    """
    Создаёт нового пользователя в базе данных.

    Выполняет проверку на уникальность username и email, хеширует пароль,
    сохраняет пользователя и возвращает созданный объект.

    Args:
        user_in (UserCreate): Pydantic-схема с данными для создания пользователя
                              (username, email, password).
        db (AsyncSession): Асинхронная сессия SQLAlchemy.

    Returns:
        User: Созданный объект модели User (с заполненными полями id и created_at).

    Raises:
        HTTPException: Если пользователь с таким username или email уже существует,
                       возвращает статус 400 (Bad Request).
    """
    result = await db.execute(
        select(User).where(
            (User.email == user_in.email) | (User.username == user_in.username)
        )
    )

    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Username or email already registered"
                )

    user_data = user_in.model_dump()
    user_data.pop("repeat_password")
    logger.info(f"[create_user] Creating user: username={user_data['username']}, email={user_data['email']}")

    password = hash_password(user_data.pop('password'))

    user = User(**user_data, password=password)
    db.add(user)
    await db.commit()
    await db.refresh(user)

    logger.info(f"[create_user] User created: id={user.id}, username={user.username}")

    return user


async def authenticate_user(
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Аутентифицирует пользователя и возвращает объект User."""
    user = await get_user_by_username(username=login_data.username, db=db)

    if not user or not verify_password(login_data.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def refresh_token_verification(
    refresh_data: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    """ Проверка refresh токена для выдачи user из него, """
    # 1. Декодируем refresh токен
    payload = decode_token(refresh_data.refresh_token)

    # 2. Проверяем тип
    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    # 3. Проверяем пользователя
    user_id = payload.get("user_id")
    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    return user