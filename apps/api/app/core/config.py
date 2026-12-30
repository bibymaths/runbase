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

    # Who may use the API (see docs/deployment.md#authentication), as in studybase:
    #   jwt (default): users with passwords (users table); POST /auth/login
    #       issues a JSON Web Token.  Roles: user (submits jobs) < admin.
    #   single-user: one admin, ADMIN_USERNAME / ADMIN_PASSWORD below.
    #   none: no login; only requests from this machine are accepted, as an
    #       admin (local use only; refused in production).
    auth_mode: Literal["none", "single-user", "jwt"] = "jwt"
    # Secret that signs the tokens (32+ characters; required in production).
    # Unset in development: a random one per process (logins end on restart).
    jwt_secret: str | None = None
    # How long a login lasts, in minutes.
    jwt_expire_minutes: int = Field(480, gt=0)
    # single-user: the one admin.  jwt: the first admin, created at start-up
    # when no user of that name (an email) exists.
    admin_username: str | None = None
    admin_password: str | None = None

    # Database connection string (SQLAlchemy URL).
    #   SQLite (default, no server needed): sqlite:///./data/app.db
    #   PostgreSQL (install the "postgres" extra):
    #     postgresql+psycopg://user:password@host:5432/dbname
    # A relative SQLite path is resolved from the working directory.
    database_url: str = "sqlite:///./data/app.db"
    # Run the Alembic migrations when the API starts.  Turn off when they are
    # applied separately (python -m app.db.migrate).
    auto_migrate: bool = True

    # Folder for job working directories (always local), and for artifacts with
    # STORAGE_BACKEND=local.
    artifact_storage_root: str = "storage_data"
    # Where artifacts are kept: local (ARTIFACT_STORAGE_ROOT) or s3 (S3 or an
    # S3-compatible service such as MinIO; the S3_* settings below; install
    # the "s3" extra).
    storage_backend: Literal["local", "s3"] = "local"
    # STORAGE_BACKEND=s3.  S3_ENDPOINT_URL for MinIO and the like (e.g.
    # http://localhost:9000); unset for AWS.  Credentials may also come from
    # the usual AWS settings (AWS_ACCESS_KEY_ID, ~/.aws, an instance role).
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = None
    s3_secret_access_key: str | None = None
    s3_bucket_name: str | None = None
    s3_region: str | None = None
    # Key prefix inside the bucket, e.g. a deployment name (studybase uses
    # S3_PREFIX the same way, so both can share one bucket).
    s3_prefix: str = ""
    # Retention, in days after a job finished; 0 keeps them for ever (the
    # default).  python -m app.cleanup shows what is due, --apply deletes it.
    retention_workdir_days: int = Field(0, ge=0)
    retention_artifact_days: int = Field(0, ge=0)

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

    # Where the worker runs jobs: local (in its own processes) or slurm (sbatch;
    # the worker then needs sbatch, squeue, sacct and scancel on PATH, and a
    # filesystem it shares with the compute nodes for ARTIFACT_STORAGE_ROOT).
    scheduler: Literal["local", "slurm"] = "local"
    # SLURM options for every job, each left out of the batch script when
    # empty (the cluster's defaults then apply). A tool's resource_defaults_json
    # overrides them: partition, account, qos, time, memory_mb, cpu.
    slurm_partition: str = ""
    slurm_account: str = ""
    slurm_qos: str = ""
    # Time limit as SLURM takes it (minutes, or D-HH:MM:SS). Empty: the job's
    # own timeout (DEFAULT_JOB_TIMEOUT unless the job names one).
    slurm_time: str = ""
    # Memory per node as SLURM takes it, e.g. 4G.
    slurm_mem: str = ""
    slurm_cpus_per_task: str = ""

    # After-job hooks (app/hooks): comma-separated module:function paths,
    # called after a job finishes; installed packages can add more through the
    # "platform.hooks" entry point group.
    after_job_hooks: str = ""
    # The time each hook may take, in seconds; one that runs longer is
    # recorded as hook.timeout on the job (the job's status never changes).
    hook_timeout_seconds: int = Field(300, gt=0)

    # The time a tool's build from source (cargo, Maven, Gradle) may take, in
    # seconds, before the job fails. Builds are kept per tool, so only the
    # first one is slow.
    build_timeout_seconds: int = Field(1800, gt=0)

    # The address space each job may use, in MiB (RLIMIT_AS, on Linux); 0 for
    # no limit. A tool's resource_defaults_json memory_mb overrides it. Some
    # runtimes reserve far more than they use (the JVM sizes its heap from the
    # machine's memory: jar tools pass -Xmx1g unless told otherwise).
    job_memory_limit_mb: int = Field(4096, ge=0)

    # The engine for container tools: auto takes the first installed of
    # apptainer, podman and docker; a tool's resource_defaults_json
    # container_engine overrides it.
    container_engine: Literal["auto", "apptainer", "podman", "docker"] = "auto"
    # Options added to every container run, e.g. "--cpus 2" or, for
    # Apptainer, "--nv" for GPUs.
    container_options: str = ""

    # The licence of jobs' RO-Crates (GET /jobs/{id}/ro-crate), as a URL, e.g.
    # https://creativecommons.org/licenses/by/4.0/. Empty: the crate says that
    # no licence was set.
    ro_crate_license: str = ""
    # The most jobs one sweep may create (POST /sweeps).
    max_sweep_size: int = Field(1000, gt=0)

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
        if self.auth_mode == "none":
            problems.append("AUTH_MODE is none: use jwt or single-user in production")
        if self.auth_mode in {"jwt", "single-user"} and len(self.jwt_secret or "") < 32:
            problems.append("JWT_SECRET is not set or shorter than 32 characters")
        if self.auth_mode == "single-user" and (
            not self.admin_username or len(self.admin_password or "") < 12
        ):
            problems.append(
                "ADMIN_USERNAME and ADMIN_PASSWORD (12+ characters) are needed for single-user"
            )
        if self.storage_backend == "s3" and not self.s3_bucket_name:
            problems.append("STORAGE_BACKEND is s3 but S3_BUCKET_NAME is not set")
        origins = self.cors_origin_list()
        if "*" in origins:
            problems.append("CORS_ORIGINS is '*': list the allowed origins instead")
        if any("localhost" in o or "127.0.0.1" in o for o in origins):
            problems.append("CORS_ORIGINS names localhost: set the web app's public origin")
        return problems


settings = Settings()
