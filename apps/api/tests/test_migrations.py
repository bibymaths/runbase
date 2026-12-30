"""One schema source: the Alembic migrations, matched by the models (#22).

* Migrating to head builds exactly the schema the models describe.
* Migrations go down and up again.
* The API migrates the configured database when it starts.
* ``packages/db/schema.sql`` is generated from the migrations, not edited.

These tests run on a temporary SQLite file.  Set MIGRATION_TEST_DATABASE_URL
to an empty database to run them on another backend (CI does this for
PostgreSQL).
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import inspect, text

API_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = API_DIR.parent.parent


@pytest.fixture
def migration_url(tmp_path) -> str:
    return os.environ.get("MIGRATION_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'mig.db'}"


def _diffs(url: str) -> list:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    import app.models  # noqa: F401 - registers every table
    from app.db.session import create_engine_for
    from app.models.base import Base

    engine = create_engine_for(url)
    try:
        with engine.connect() as conn:
            ctx = MigrationContext.configure(
                conn, opts={"compare_type": True, "compare_server_default": True}
            )
            return compare_metadata(ctx, Base.metadata)
    finally:
        engine.dispose()


def _tables(url: str) -> set[str]:
    from app.db.session import create_engine_for

    engine = create_engine_for(url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_upgrade_head_matches_models(migration_url):
    from app.db import migrate

    migrate.upgrade_head(migration_url)
    try:
        assert _diffs(migration_url) == []
    finally:
        migrate.run(migration_url, "downgrade", "base")


def test_downgrade_then_upgrade(migration_url):
    from app.db import migrate

    migrate.upgrade_head(migration_url)
    migrate.run(migration_url, "downgrade", "base")
    assert _tables(migration_url) <= {"alembic_version"}
    migrate.upgrade_head(migration_url)
    try:
        assert "jobs" in _tables(migration_url)
    finally:
        migrate.run(migration_url, "downgrade", "base")


def test_timestamps_round_trip_as_aware_utc(migration_url):
    """Timestamps are real timestamps on both backends, read back in UTC."""
    from sqlalchemy.orm import Session

    from app.db import migrate
    from app.db.session import create_engine_for
    from app.models.tool import Tool

    migrate.upgrade_head(migration_url)
    engine = create_engine_for(migration_url)
    try:
        with Session(engine) as db:
            tool = Tool(slug="ts", name="TS", runtime_type="python", install_mode="pypi")
            db.add(tool)
            db.commit()
            db.refresh(tool)
            assert isinstance(tool.created_at, datetime)
            assert tool.created_at.utcoffset().total_seconds() == 0
            assert abs((datetime.now(UTC) - tool.created_at).total_seconds()) < 120
    finally:
        engine.dispose()
        migrate.run(migration_url, "downgrade", "base")


def test_app_startup_migrates_the_configured_database(tmp_path, monkeypatch):
    """A fresh SQLite file gets its tables when the API starts."""
    from app.core.config import settings
    from app.db import session
    from app.main import app

    db_file = tmp_path / "fresh" / "app.db"
    url = f"sqlite:///{db_file}"
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "auto_migrate", True)
    monkeypatch.setattr(settings, "admin_username", "first@example.org")
    monkeypatch.setattr(settings, "admin_password", "first admin password")
    monkeypatch.setattr(session, "_engine", None)
    monkeypatch.setattr(session, "_sessionmaker", None)
    try:
        import asyncio

        async def _start_and_stop():
            async with app.router.lifespan_context(app):
                pass

        asyncio.run(_start_and_stop())
        assert {"jobs", "tools", "alembic_version"} <= _tables(url)
        from app.db.session import create_engine_for

        engine = create_engine_for(url)
        with engine.connect() as conn:
            # The first admin (ADMIN_USERNAME) is created at start-up.
            assert conn.execute(text("SELECT count(*) FROM users")).scalar() == 1
        engine.dispose()
    finally:
        if session._engine is not None:
            session._engine.dispose()


def test_schema_sql_is_generated_from_migrations():
    proc = subprocess.run(
        [sys.executable, str(API_DIR / "scripts" / "dump_schema.py"), "--check"],
        cwd=REPO_DIR,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_docker_compose_does_not_load_schema_sql():
    compose = (REPO_DIR / "infra" / "docker-compose.yml").read_text()
    assert "schema.sql" not in compose


def test_api_timestamps_carry_their_zone(client):
    """Timestamps leave the API as ISO 8601 in UTC, which browsers parse alike."""
    r = client.post(
        "/tools",
        json={
            "slug": "zone-check",
            "name": "Zone",
            "runtime_type": "python",
            "install_mode": "pypi",
        },
    )
    assert r.status_code == 201, r.text
    created = r.json()["created_at"]
    assert created.endswith(("Z", "+00:00")), created
    assert datetime.fromisoformat(created).utcoffset().total_seconds() == 0
