from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool

from backend.core.config import config_settings


db_url = config_settings.DATABASE_URL

def make_engine_and_sessions():
    engine = create_async_engine(db_url, poolclass=NullPool)
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)