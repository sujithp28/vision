"""Database engine and session management.

The engine is created lazily, on first use, from the ``DATABASE_URL``
environment variable (default: a local SQLite file). Creating it at import
time made the whole package unimportable without a PostgreSQL driver.
"""

from __future__ import annotations

import os
from collections.abc import Generator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

DEFAULT_DATABASE_URL = "sqlite:///./visionforge.db"


def get_database_url() -> str:
    """Return the configured database URL."""
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def _enable_sqlite_pragmas(dbapi_connection: Any, _record: Any) -> None:
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
    finally:
        cursor.close()


@lru_cache(maxsize=8)
def get_engine(url: str | None = None) -> Engine:
    """Return a cached engine for ``url`` (or the configured URL).

    SQLite gets SQLite-appropriate settings: no connection-pool sizing
    arguments, cross-thread use allowed (FastAPI runs sync code in a thread
    pool), WAL journaling and enforced foreign keys. In-memory SQLite uses a
    single shared connection so every session sees the same database.
    """
    database_url = url or get_database_url()
    if database_url.startswith("sqlite"):
        kwargs: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
        if ":memory:" in database_url or database_url in ("sqlite://", "sqlite:///"):
            kwargs["poolclass"] = StaticPool
        engine = create_engine(database_url, **kwargs)
        event.listen(engine, "connect", _enable_sqlite_pragmas)
        return engine
    return create_engine(
        database_url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
    )


def get_sessionmaker(url: str | None = None) -> sessionmaker[Session]:
    """Return a session factory bound to the engine for ``url``."""
    return sessionmaker(bind=get_engine(url), class_=Session, expire_on_commit=False)


def get_session() -> Generator[Session, None, None]:
    """Yield a database session (FastAPI dependency).

    Usage::

        @router.get("/")
        def my_route(db: Session = Depends(get_session)) -> ...:
            ...
    """
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()
