"""Column types that behave the same on SQLite and PostgreSQL.

They match the baseline migration (``alembic/versions/0001_baseline.py``):
JSONB and ``TIMESTAMP WITH TIME ZONE`` on PostgreSQL, JSON and DATETIME on
SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, DateTime
from sqlalchemy.dialects.postgresql import JSONB as _PG_JSONB
from sqlalchemy.types import TypeDecorator

# JSONB on PostgreSQL, JSON elsewhere (SQLite).
JSONB = _PG_JSONB().with_variant(JSON(), "sqlite")


class UTCDateTime(TypeDecorator):
    """A timestamp with time zone, always handed back as an aware UTC datetime.

    PostgreSQL keeps the zone (TIMESTAMPTZ).  SQLite has no zone, so the value
    is stored as naive UTC and read back with ``tzinfo=UTC``.  A naive value
    passed in is taken to be UTC already.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        value = value.astimezone(UTC)
        if dialect.name == "sqlite":
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):  # pragma: no cover - SQLite text values
            value = datetime.fromisoformat(value)
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
