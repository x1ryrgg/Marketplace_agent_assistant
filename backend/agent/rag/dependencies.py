from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import RAGCollection
from backend.core.logging_settings import logger


async def get_active_collection_name(db: AsyncSession) -> str:
    result = await db.execute(
        select(RAGCollection.collection_name)
        .where(RAGCollection.active.is_(True))
    )

    collection_name = result.scalar_one_or_none()

    if collection_name is None:
        logger.info("No active collection found")
        return

    return collection_name


async def get_collection_by_name(
    collection_name: str,
    db: AsyncSession,
) -> RAGCollection | None:
    result = await db.execute(
        select(RAGCollection).where(
            RAGCollection.collection_name == collection_name
        )
    )

    return result.scalar_one_or_none()


async def create_collection(db: AsyncSession, collection_name: str, active: bool = False) -> RAGCollection:
    collection = RAGCollection(
        collection_name=collection_name,
        active=active
    )

    db.add(collection)

    return collection

