"""Shared pytest configuration and fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from pydantic import SecretStr, ValidationError
from sqlalchemy import Engine, text
from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.persistence.db import build_engine

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def make_test_settings(**overrides: object) -> Settings:
    """Build test settings, picking up local ``.env`` DB credentials when present."""
    try:
        base = Settings()
        defaults: dict[str, object] = {
            "app_env": "test",
            "log_level": "WARNING",
            "api_docs_enabled": True,
            "postgres_host": base.postgres_host,
            "postgres_port": base.postgres_port,
            "postgres_user": base.postgres_user,
            "postgres_password": base.postgres_password,
            "postgres_db": base.postgres_db,
            "postgres_test_db": base.postgres_test_db,
            "db_pool_size": base.db_pool_size,
            "db_statement_timeout_ms": base.db_statement_timeout_ms,
            "simulation_scenario": base.simulation_scenario,
        }
    except ValidationError:
        defaults = {
            "app_env": "test",
            "log_level": "WARNING",
            "api_docs_enabled": True,
            "postgres_host": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "postgres_port": int(os.environ.get("POSTGRES_PORT", "5432")),
            "postgres_user": os.environ.get("POSTGRES_USER", "eoa"),
            "postgres_password": SecretStr(
                os.environ.get("POSTGRES_PASSWORD", "test-only-password")
            ),
            "postgres_db": os.environ.get("POSTGRES_DB", "eoa"),
            "postgres_test_db": os.environ.get("POSTGRES_TEST_DB", "eoa_test"),
            "db_pool_size": 5,
            "db_statement_timeout_ms": 15_000,
            "simulation_scenario": "orders_web_outage",
        }
    defaults.update(overrides)
    return Settings.model_construct(**defaults)  # type: ignore[arg-type]


@pytest.fixture(scope="session")
def pg_engine() -> Iterator[Engine]:
    """Connect to the local PostgreSQL test database and apply migrations.

    Skips integration tests cleanly when PostgreSQL is not reachable.
    """
    settings = make_test_settings()
    engine = build_engine(settings, database=settings.postgres_test_db)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except (OperationalError, InterfaceError) as exc:
        engine.dispose()
        pytest.skip(f"PostgreSQL test database not reachable: {exc}")

    alembic_cfg = Config(str(BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    alembic_cfg.attributes["skip_logging_config"] = True
    with engine.connect() as conn:
        alembic_cfg.attributes["connection"] = conn
        command.upgrade(alembic_cfg, "head")

    yield engine
    engine.dispose()


@pytest.fixture()
def db_session(pg_engine: Engine) -> Iterator[Session]:
    """Transactional session using savepoints so ``session.commit()`` rolls back cleanly."""
    connection = pg_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()
