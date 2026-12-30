"""Run the Alembic migrations: the one source of the schema.

    python -m app.db.migrate                 # upgrade DATABASE_URL to head
    python -m app.db.migrate downgrade -1    # any other alembic command

The API runs ``upgrade_head`` at start-up unless ``AUTO_MIGRATE=false``.
"""

from __future__ import annotations

import sys
from pathlib import Path

from alembic import command
from alembic.config import CommandLine, Config

API_DIR = Path(__file__).resolve().parents[2]


def alembic_config(url: str | None = None) -> Config:
    """An Alembic config for this API; ``url`` defaults to DATABASE_URL."""
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    if url is not None:
        cfg.set_main_option("sqlalchemy.url", url)
    # Keep the caller's logging (the API's, or pytest's).
    cfg.attributes["configure_logger"] = False
    return cfg


def upgrade_head(url: str | None = None) -> None:
    command.upgrade(alembic_config(url), "head")


def run(url: str | None, *args: str) -> None:
    """Run an alembic command line (e.g. ``"downgrade", "base"``) on ``url``."""
    cli = CommandLine(prog="python -m app.db.migrate")
    options = cli.parser.parse_args(list(args))
    cfg = alembic_config(url)
    cfg.cmd_opts = options
    cli.run_cmd(cfg, options)


def main(argv: list[str]) -> None:
    if not argv:
        upgrade_head()
        return
    run(None, *argv)


if __name__ == "__main__":  # pragma: no cover
    main(sys.argv[1:])
