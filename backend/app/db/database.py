from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from app.core.config import settings

# Safely extract database URL regardless of uppercase/lowercase setting name
db_url = getattr(settings, "DATABASE_URL", None) or getattr(settings, "database_url", None) or "sqlite+aiosqlite:///./trading.db"

# Apply check_same_thread only if using SQLite
connect_args = {"check_same_thread": False} if "sqlite" in str(db_url) else {}

# Create the async engine
engine = create_async_engine(
    str(db_url),
    echo=False,
    future=True,
    connect_args=connect_args
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for injecting DB sessions into FastAPI routes."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()