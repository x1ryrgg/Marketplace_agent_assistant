from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from backend.core.config import agent_settings


dsn = agent_settings.DATABASE_LANGGRAPH_URL


async def migrate_checkpointer():
    async with AsyncPostgresSaver.from_conn_string(dsn) as checkpointer:
        await checkpointer.setup()


if __name__ == "__main__":
    import asyncio

    asyncio.run(
        migrate_checkpointer(),
        loop_factory=asyncio.SelectorEventLoop
    )