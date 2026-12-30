"""Database engine and sessions.

The engine is created on first use, not at import, so importing the app needs
no database driver and no server.  Use :func:`create_engine_for` wherever an
engine is needed (API, worker, runners), so every connection gets the same
set-up.
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_engine: Engine | None = None
_sessionmaker: sessionmaker[Session] | None = None


def _sqlite_file(url: str) -> Path | None:
    """The database file of a SQLite URL, or None (in memory, or not SQLite)."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite":
        return None
    database = parsed.database
    if not database or database == ":memory:" or database.startswith("file:"):
        return None
    return Path(database)


def engine_options(url: str) -> dict[str, Any]:
    """Engine options for ``url``: a connection pool only for server databases."""
    if make_url(url).get_backend_name() == "sqlite":
        # The worker's threads and the API share connections across threads.
        return {"connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True, "pool_size": 10, "max_overflow": 20}


def create_engine_for(url: str, **kwargs: Any) -> Engine:
    """Create an engine for ``url`` with the platform's connection set-up.

    SQLite: creates the database file's folder and turns on foreign keys (so
    ``ON DELETE CASCADE`` behaves as on PostgreSQL) on every connection, and
    WAL journalling for a file (readers do not block the writer).
    """
    options = {**engine_options(url), **kwargs}
    if "poolclass" in kwargs:
        # The caller chose the pool (e.g. NullPool for migrations): its own sizes.
        options.pop("pool_size", None)
        options.pop("max_overflow", None)
    if make_url(url).get_backend_name() != "sqlite":
        return create_engine(url, **options)

    db_file = _sqlite_file(url)
    if db_file is not None:
        db_file.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, **options)

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        if db_file is not None:
            cur.execute("PRAGMA journal_mode=WAL")
            # Wait for a writer in another process (API and worker) instead
            # of failing at once with "database is locked".
            cur.execute("PRAGMA busy_timeout=30000")
        cur.close()

    return engine


def get_engine() -> Engine:
    """The API's engine, built from ``settings.database_url`` on first use."""
    global _engine
    if _engine is None:
        _engine = create_engine_for(settings.database_url)
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    global _sessionmaker
    if _sessionmaker is None:
        _sessionmaker = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _sessionmaker


def SessionLocal() -> Session:  # noqa: N802 - kept as the familiar factory name
    """A new session on the API's engine."""
    return get_sessionmaker()()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
