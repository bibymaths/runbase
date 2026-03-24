"""Test configuration — SQLite in-memory database for unit tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.sqlite.base import SQLiteTypeCompiler
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 — register all ORM models before create_all
from app.db.session import get_db
from app.main import app
from app.models.base import Base


# SQLite does not have JSONB; map it to TEXT for tests.
# This only affects test-time DDL rendering for the SQLite dialect.
def _sqlite_visit_JSONB(self, type_, **kw: object) -> str:
    """Render JSONB as TEXT for the SQLite dialect during tests."""
    return "TEXT"


SQLiteTypeCompiler.visit_JSONB = _sqlite_visit_JSONB  # type: ignore[attr-defined]

# StaticPool ensures all sessions share the same in-memory connection so that
# tables created by create_all() are visible to every subsequent query.
_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
_SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


@pytest.fixture(scope="session", autouse=True)
def _create_tables():
    """Create all tables once for the test session, then tear down."""
    Base.metadata.create_all(bind=_engine)
    yield
    Base.metadata.drop_all(bind=_engine)


def _override_get_db():
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)
