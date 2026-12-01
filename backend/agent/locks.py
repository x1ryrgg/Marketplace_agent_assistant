from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncConnection


# Пространство имён блокировок AI-чата
LOCK_NAMESPACE = 74123


async def acquire_conversation_lock(
    engine: AsyncEngine,
    conversation_id: int,
) -> AsyncConnection | None:
    """
    Пытается получить блокировку диалога.

    Возвращает соединение, если блокировка получена.
    Возвращает None, если диалог уже обрабатывается.
    """
    connection = await engine.connect()

    try:
        result = await connection.execute(
            text("SELECT pg_try_advisory_lock(:namespace, :key)"),
            {
                "namespace": LOCK_NAMESPACE,
                "key": conversation_id,
            },
        )

        acquired = result.scalar_one()
        await connection.commit()

        if not acquired:
            await connection.close()
            return None

        return connection

    except Exception:
        await connection.close()
        raise


async def release_conversation_lock(
    connection: AsyncConnection,
    conversation_id: int,
) -> None:
    """Освобождает блокировку и закрывает соединение."""
    try:
        result = await connection.execute(
            text("SELECT pg_advisory_unlock(:namespace, :key)"),
            {
                "namespace": LOCK_NAMESPACE,
                "key": conversation_id,
            },
        )
        unlocked = result.scalar_one()
        await connection.commit()

        if not unlocked:
            raise RuntimeError("Conversation lock was not held")

    except Exception:
        await connection.invalidate()
        raise
    finally:
        await connection.close()