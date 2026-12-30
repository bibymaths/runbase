"""
Configuration of the API: every setting comes from the environment or a .env
file, with the defaults below.  infra/.env.example documents each one.

Files read, later ones winning: ``infra/.env`` (the one place for a
deployment's settings, shared with the web app), then ``apps/api/.env``.
``ENV_FILE`` overrides the list: paths separated by the OS path separator, or
empty for none (the test suite uses that).  Real environment variables win
over both files.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = API_DIR.parent.parent

# The accent colours the web app knows (apps/web/components/ui/accent-picker.tsx).
Accent = Literal["turquoise", "violet", "rose", "amber", "sky", "emerald"]


def env_files() -> tuple[Path, ...] | None:
    if "ENV_FILE" in os.environ:
        paths = tuple(Path(p) for p in os.environ["ENV_FILE"].split(os.pathsep) if p)
        return paths or None
    return (REPO_DIR / "infra" / ".env", API_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=env_files(), extra="ignore")

    # development (default) or production.  In production the API refuses to
    # start while a required setting is missing (see production_problems()).
    environment: Literal["development", "production"] = "development"
    # Name shown in the API docs and the web app.
    project_name: str = "Runbase"
    # Contact shown in the API docs (OpenAPI); empty for none.
    contact_email: str = ""
    # The web app's accent colour until a user picks one.
    accent_color: Accent = "turquoise"

    # Database connection string (SQLAlchemy URL).
    #   SQLite (default, no server needed): sqlite:///./data/app.db
    #   PostgreSQL (install the "postgres" extra):
    #     postgresql+psycopg://user:password@host:5432/dbname
    # A relative SQLite path is resolved from the working directory.
    database_url: str = "sqlite:///./data/app.db"
    # Run the Alembic migrations when the API starts.  Turn off when they are
    # applied separately (python -m app.db.migrate).
    auto_migrate: bool = True

    # Folder for job working directories, uploads and artifacts.
    artifact_storage_root: str = "storage_data"

    # Job execution: the timeout a job gets when it names none, and the most
    # a job may ask for (seconds).
    default_job_timeout: int = Field(3600, gt=0)
    max_job_timeout: int = Field(86400, gt=0)
    # How often a failed job may be retried.
    max_retries: int = Field(3, ge=0)
    # Worker: jobs run at the same time (python -m app.workers --workers),
    # seconds between polls, and jobs taken per run in --batch mode.
    worker_concurrency: int = Field(4, gt=0)
    worker_poll_interval: float = Field(2.0, gt=0)
    batch_size: int = Field(10, gt=0)

    # Seashells live terminal streaming of job output (sends it to that server).
    seashells_enabled: bool = False
    seashells_url: str = "https://seashells.io"

    # Browser origins allowed to call the API, comma-separated (the web app
    # calls it from the browser).  Empty: no CORS headers.  "*" and localhost
    # are refused in production.
    cors_origins: str = "http://localhost:3000"

    @model_validator(mode="after")
    def _timeouts_fit(self) -> Settings:
        if self.default_job_timeout > self.max_job_timeout:
            raise ValueError("DEFAULT_JOB_TIMEOUT is larger than MAX_JOB_TIMEOUT")
        return self

    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def production_problems(self) -> list[str]:
        """What production mode needs and is missing (empty in development)."""
        if self.environment != "production":
            return []
        problems = []
        origins = self.cors_origin_list()
        if "*" in origins:
            problems.append("CORS_ORIGINS is '*': list the allowed origins instead")
        if any("localhost" in o or "127.0.0.1" in o for o in origins):
            problems.append("CORS_ORIGINS names localhost: set the web app's public origin")
        return problems


settings = Settings()
