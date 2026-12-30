"""The database engine is built on first use, not at import (#17)."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

API_DIR = Path(__file__).resolve().parent.parent


def _run(code: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", textwrap.dedent(code)],
        cwd=API_DIR,
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_app_imports_without_the_server_driver():
    """A PostgreSQL URL must not need its driver until a connection is made."""
    result = _run(
        """
        import sys
        sys.modules["psycopg"] = None  # as if the driver were not installed
        sys.modules["psycopg2"] = None
        import app.main
        from app.db import session
        assert session._engine is None, "engine was created at import time"
        print("ok")
        """,
        DATABASE_URL="postgresql+psycopg://user:pw@localhost:5432/nodb",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "ok"


def test_engine_is_created_lazily_from_the_settings(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.db import session

    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path}/lazy.db")
    monkeypatch.setattr(session, "_engine", None)
    monkeypatch.setattr(session, "_sessionmaker", None)

    engine = session.get_engine()
    assert engine.url.database == f"{tmp_path}/lazy.db"
    assert session.get_engine() is engine
    db = session.SessionLocal()
    try:
        assert db.bind is engine
    finally:
        db.close()
    engine.dispose()
