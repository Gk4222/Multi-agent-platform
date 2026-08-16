"""Async SQLAlchemy engine/session with lazy creation and a reachability probe."""
from __future__ import annotations
import logging
from typing import AsyncIterator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import get_settings

log = logging.getLogger(__name__)
_engine = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def _init() -> None:
    global _engine, _sessionmaker
    if _engine is None:
        s = get_settings()
        _engine = create_async_engine(s.async_database_url(), pool_pre_ping=True, future=True)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    _init()
    assert _sessionmaker is not None
    async with _sessionmaker() as session:
        yield session


async def db_healthcheck() -> dict:
    """Never raises -- returns a status dict for the /health endpoint."""
    try:
        _init()
        assert _sessionmaker is not None
        async with _sessionmaker() as session:
            await session.execute(text("SELECT 1"))
        return {"available": True, "detail": "connected"}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": f"{type(exc).__name__}: {exc}"}
