"""Database engine and sessions.

The engine is created on first use, not at import, so importing the app needs
no database driver and no server.  Use :func:`create_engine_for` wherever an
engine is needed (API, worker, runners), so every connection gets the same
set-up.
"""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_engine: Engine | None = None
_sessionmaker: sessionmaker[Session] | None = None


def create_engine_for(url: str, **kwargs: Any) -> Engine:
    """Create an engine for ``url`` with the platform's connection set-up."""
    kwargs.setdefault("pool_pre_ping", True)
    return create_engine(url, **kwargs)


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
