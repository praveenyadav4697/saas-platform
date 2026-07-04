"""Async SQLAlchemy session factory and engine.

`async_session_factory` is the one source of truth for sessions — used by
FastAPI deps, Celery tasks, and the Alembic env (via `connection.sync_engine`).
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base for all ORM models. Models import this and subclass it."""


# `pool_pre_ping` recycles dead connections transparently — important because
# the dev Postgres container is often restarted while the worker is idle.
engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

async_session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)
