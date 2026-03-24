"""Standalone PostgreSQL connection utility for scripts and migrations.

This module is intentionally framework-agnostic (no FastAPI, no SQLAlchemy).
Use it for admin scripts, one-off migrations, or CLI tooling that needs direct
database access without the full application stack.

Usage (run from the ``packages/db/`` directory):

    cd packages/db
    python -c "
    from client import get_connection
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute('SELECT version()')
            print(cur.fetchone())
    "

Or use ``PYTHONPATH`` to invoke from the repository root:

    PYTHONPATH=packages/db python -c "
    from client import get_connection
    with get_connection() as conn: ...
    "

Environment variables (can also be set via a .env file in this directory):

    DATABASE_URL  Full connection string, e.g.
                  postgresql://user:pass@localhost:5432/bioplatform
                  Takes precedence over all individual vars below.
    DB_HOST       Default: localhost
    DB_PORT       Default: 5432
    DB_NAME       Default: bioplatform
    DB_USER       Default: bioplatform
    DB_PASSWORD   Default: bioplatform
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Generator

try:
    import psycopg2
    from psycopg2.extensions import connection as PgConnection
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "psycopg2 is required. Install it with: pip install psycopg2-binary"
    ) from exc

# ---------------------------------------------------------------------------
# .env loader (lightweight, no external deps required)
# ---------------------------------------------------------------------------

def _load_dotenv(path: Path) -> None:
    """Parse ``KEY=VALUE`` pairs from *path* into os.environ (no-op if missing).

    Supported formats per line:
      KEY=value          plain value
      KEY="value"        double-quoted (quotes stripped)
      KEY='value'        single-quoted (quotes stripped)
      # comment          ignored
      (blank line)       ignored

    Values are set only if the key is not already present in the environment
    (i.e. explicit env vars always win over .env files).
    """
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, raw = line.partition("=")
        key = key.strip()
        raw = raw.strip()
        # Strip matching outer quotes (single or double), one pair only.
        if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ('"', "'"):
            raw = raw[1:-1]
        os.environ.setdefault(key, raw)


_load_dotenv(Path(__file__).parent / ".env")
_load_dotenv(Path(__file__).parent.parent.parent / "infra" / ".env")


# ---------------------------------------------------------------------------
# DSN resolution
# ---------------------------------------------------------------------------

def build_dsn() -> str:
    """Return a libpq DSN string from environment variables."""
    if url := os.environ.get("DATABASE_URL"):
        return url
    host = os.environ.get("DB_HOST", "localhost")
    port = os.environ.get("DB_PORT", "5432")
    name = os.environ.get("DB_NAME", "bioplatform")
    user = os.environ.get("DB_USER", "bioplatform")
    password = os.environ.get("DB_PASSWORD", "bioplatform")
    return f"postgresql://{user}:{password}@{host}:{port}/{name}"


# ---------------------------------------------------------------------------
# Connection helpers
# ---------------------------------------------------------------------------

def get_connection(**kwargs: object) -> "PgConnection":
    """Return a new psycopg2 connection.

    Any keyword arguments are forwarded to ``psycopg2.connect`` and override
    values derived from the environment.
    """
    dsn = build_dsn()
    return psycopg2.connect(dsn, **kwargs)


@contextmanager
def get_connection_ctx(**kwargs: object) -> "Generator[PgConnection, None, None]":
    """Context manager that yields a connection and closes it on exit."""
    conn = get_connection(**kwargs)
    try:
        yield conn
    finally:
        conn.close()


def execute_sql_file(path: str | Path, *, autocommit: bool = False) -> None:
    """Execute all SQL statements in *path* against the configured database."""
    sql = Path(path).read_text()
    with get_connection_ctx() as conn:
        conn.autocommit = autocommit
        with conn.cursor() as cur:
            cur.execute(sql)
        if not autocommit:
            conn.commit()
