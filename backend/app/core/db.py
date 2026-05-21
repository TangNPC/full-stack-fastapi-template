from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession as SAAsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import Session, create_engine

from app.core.config import settings

POSTGRES_INDEXES_NAMING_CONVENTION = {
    "ix": "%(column_0_label)s_idx",
    "uq": "%(table_name)s_%(column_0_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}
metadata = MetaData(naming_convention=POSTGRES_INDEXES_NAMING_CONVENTION)

# Synchronous engine (for existing sync deps, migrations, etc.)
engine = create_engine(
    str(settings.DATABASE_URL),
    pool_pre_ping=True,
    pool_size=20,
    max_overflow=40,
)

# Async engine (for async routes)
_async_url = str(settings.DATABASE_URL)
if _async_url.startswith("sqlite"):
    _async_url = _async_url.replace("sqlite://", "sqlite+aiosqlite://", 1)
elif _async_url.startswith("postgresql"):
    _async_url = _async_url.replace("postgresql://", "postgresql+asyncpg://", 1)
elif _async_url.startswith("mysql"):
    _async_url = _async_url.replace("mysql://", "mysql+asyncmy://", 1)

async_engine = create_async_engine(_async_url, pool_pre_ping=True)

AsyncSessionLocal = sessionmaker(
    async_engine, class_=SAAsyncSession, expire_on_commit=False
)


def get_session():
    with Session(engine) as session:
        yield session


async def get_async_session():
    async with AsyncSessionLocal() as session:
        yield session
