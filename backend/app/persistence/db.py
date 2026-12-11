"""Database engine and session management (synchronous SQLAlchemy 2.0 + pg8000).

FastAPI runs synchronous dependencies and endpoints in a worker thread pool, so a
synchronous session per request is safe and keeps transaction handling simple.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def build_engine(settings: Settings, *, database: str | None = None) -> Engine:
    engine = create_engine(
        settings.database_url(database=database),
        pool_size=settings.db_pool_size,
        pool_pre_ping=True,
        connect_args={
            "timeout": 5,
            "application_name": "eoa-backend",
        },
    )

    timeout_ms = int(settings.db_statement_timeout_ms)

    @event.listens_for(engine, "connect")
    def _set_statement_timeout(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        try:
            cursor.execute(f"SET statement_timeout = {timeout_ms}")
        finally:
            cursor.close()

    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return build_engine(get_settings())


@lru_cache(maxsize=1)
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed; rolled back on error."""
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
