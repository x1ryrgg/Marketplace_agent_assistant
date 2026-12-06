import asyncio

from backend.core.database import async_session_maker, engine
from backend.core.models import User
from backend.core.security import hash_password


async def init_users():
    async with async_session_maker() as session:
        try:
            root = User(
                username='root',
                email='root@example.com',
                password=hash_password("12345678"),
                is_admin=True,
                is_active=True,
            )

            test_user = User(
                username='testuser',
                email='testuser@example.com',
                password=hash_password("12345678"),
                is_admin=True,
                is_active=True,
            )

            session.add_all([root, test_user])

            await session.commit()

            print("\n========== SEED COMPLETED ==========")

        except Exception:
            await session.rollback()


async def main():
    try:
        await init_users()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())