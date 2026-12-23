import os
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://vaultpull:vaultpull_dev_password@localhost:5432/vaultpull_db",
)

# Async SQLAlchemy engine configured with connection pool health checks
engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)

# Session factory used by both FastAPI endpoints and FastMCP tools
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a scoped async database session per request."""
    async with AsyncSessionLocal() as session:
        yield session