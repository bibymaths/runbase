"""Alembic environment configuration — AlgoCell API.

This env.py wires Alembic to the SQLAlchemy metadata defined by the ORM
models so that ``alembic revision --autogenerate`` can detect schema diffs.
"""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

# Import all models so metadata is fully populated before autogenerate.
import app.models  # noqa: F401
from app.core.config import settings
from app.db.session import create_engine_for
from app.models.base import Base

# Alembic Config object — provides access to the .ini values.
config = context.config

# The URL comes from the settings (DATABASE_URL), unless the caller set one
# on the config (the tests do: Config.set_main_option("sqlalchemy.url", ...)).
if not config.get_main_option("sqlalchemy.url"):
    config.set_main_option("sqlalchemy.url", settings.database_url)

# Set up Python logging from the config file.
# Set up logging from the ini, except when called from code (the tests), which
# keeps the caller's logging.
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode — emit SQL to stdout."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode — connect to the database."""
    # The app's connection set-up: SQLite gets its folder, foreign keys and WAL.
    connectable = create_engine_for(
        config.get_main_option("sqlalchemy.url"),
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
