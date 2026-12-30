"""Test configuration.

The suite runs on in-memory SQLite with no environment variables set.
``TEST_DATABASE_URL`` points it at another database instead, such as the
PostgreSQL service container in CI; its tables are dropped afterwards.
"""

from __future__ import annotations

import os

# Read no .env file: a developer's settings must not leak into the tests.
os.environ["ENV_FILE"] = ""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401 — register all ORM models before create_all
from app import auth
from app.core.config import settings
from app.db.session import create_engine_for, get_db
from app.main import app
from app.models.base import Base

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or ""

# AUTH_MODE=jwt (the default) with a known secret.  The shared ``client`` logs
# in as this admin; tests/test_auth.py checks every role on its own clients.
TEST_JWT_SECRET = "test-secret-" + "x" * 32
TEST_ADMIN = "admin@example.org"
TEST_PASSWORD = "test admin password"
settings.jwt_secret = TEST_JWT_SECRET

# The same connection set-up as the app (foreign keys on SQLite).
if TEST_DATABASE_URL:
    _engine = create_engine_for(TEST_DATABASE_URL)
else:
    _engine = create_engine_for("sqlite://", poolclass=StaticPool)
_SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


@pytest.fixture(scope="session", autouse=True)
def _create_tables():
    """Create all tables once for the test session, then tear down."""
    Base.metadata.drop_all(bind=_engine)
    Base.metadata.create_all(bind=_engine)
    db = _SessionLocal()
    try:
        auth.create_user(db, TEST_ADMIN, TEST_PASSWORD, "admin")
        db.commit()
    finally:
        db.close()
    yield
    Base.metadata.drop_all(bind=_engine)
    _engine.dispose()


def _override_get_db():
    db = _SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(scope="session")
def client(_create_tables) -> TestClient:
    """A client logged in as the test admin."""
    c = TestClient(app)
    token = c.post("/auth/login", json={"username": TEST_ADMIN, "password": TEST_PASSWORD})
    assert token.status_code == 200, token.text
    c.headers["Authorization"] = f"Bearer {token.json()['access_token']}"
    return c
