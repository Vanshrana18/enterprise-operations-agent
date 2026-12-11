"""Alembic environment.

The connection comes from one of (in order):
1. ``config.attributes["connection"]`` — used by the test suite;
2. ``-x database=<name>`` — e.g. ``alembic -x database=eoa_test upgrade head``;
3. the application settings (``POSTGRES_*`` environment variables / ``.env``).
"""

from __future__ import annotations

from logging.config import fileConfig

from sqlalchemy import Connection, create_engine, pool

from alembic import context
from app.core.config import get_settings
from app.persistence.models import Base

config = context.config
if config.config_file_name is not None and not config.attributes.get("skip_logging_config"):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _configure_and_run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    settings = get_settings()
    url = settings.database_url(database=context.get_x_argument(as_dictionary=True).get("database"))
    context.configure(
        url=url.render_as_string(hide_password=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    existing = config.attributes.get("connection")
    if existing is not None:
        _configure_and_run(existing)
        return

    settings = get_settings()
    database = context.get_x_argument(as_dictionary=True).get("database")
    engine = create_engine(settings.database_url(database=database), poolclass=pool.NullPool)
    with engine.connect() as connection:
        _configure_and_run(connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
