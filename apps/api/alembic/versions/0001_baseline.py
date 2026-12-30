"""baseline — AlgoCell computation-job platform schema

Revision ID: 0001_baseline
Revises:
Create Date: 2026-03-26

Baseline migration that creates all tables for the AlgoCell platform.
The migrations are the one source of the schema: the ORM models match them
(tests/test_migrations.py), and packages/db/schema.sql is generated from
them (scripts/dump_schema.py).

Design notes
------------
- Timestamp columns use ``TIMESTAMP WITH TIME ZONE`` (TIMESTAMPTZ) in
  PostgreSQL for timezone safety; this resolves to a generic DATETIME type
  on SQLite (used in tests), which is acceptable.
- JSON columns use ``JSONB`` on PostgreSQL for binary storage and indexing;
  the ``postgresql_dialect_opts`` trick is used via a custom ``JSONB`` type
  imported from ``sqlalchemy.dialects.postgresql``.  On SQLite the column
  falls back gracefully to plain TEXT.
- CHECK constraints enforce the enum values of ``app/core/enums.py``.
  They are active only on PostgreSQL; SQLite supports most CHECK constraints
  but skips them silently if the dialect doesn't enforce them.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Use JSONB on PostgreSQL; fall back to JSON elsewhere (e.g. SQLite in tests).
_JSONB = pg.JSONB().with_variant(sa.JSON(), "sqlite")

# Use TIMESTAMPTZ on PostgreSQL; fall back to DateTime elsewhere.
_TSTZ = pg.TIMESTAMP(timezone=True).with_variant(sa.DateTime(), "sqlite")


def upgrade() -> None:
    # -- users -------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String, nullable=False),
        sa.Column("display_name", sa.String(200), nullable=True),
        sa.Column("role", sa.String(10), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("updated_at", _TSTZ, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('admin', 'user', 'viewer')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_created_at", "users", ["created_at"])

    # -- tools -------------------------------------------------------------
    op.create_table(
        "tools",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("slug", sa.String(120), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("runtime_type", sa.String(20), nullable=False),
        sa.Column("install_mode", sa.String(20), nullable=False),
        sa.Column("source_reference", sa.Text, nullable=True),
        sa.Column("package_name", sa.String(200), nullable=True),
        sa.Column("executable_path", sa.Text, nullable=True),
        sa.Column("entrypoint", sa.Text, nullable=True),
        sa.Column("version", sa.String(50), nullable=True),
        sa.Column("default_command_template", sa.Text, nullable=True),
        sa.Column("input_schema_json", _JSONB, nullable=True),
        sa.Column("output_schema_json", _JSONB, nullable=True),
        sa.Column("artifact_rules_json", _JSONB, nullable=True),
        sa.Column("resource_defaults_json", _JSONB, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("updated_at", _TSTZ, server_default=sa.func.now()),
        sa.CheckConstraint("runtime_type IN ('python', 'cpp')", name="ck_tools_runtime_type"),
        sa.CheckConstraint(
            "install_mode IN ('submodule', 'pypi', 'binary')", name="ck_tools_install_mode"
        ),
    )
    op.create_index("ix_tools_slug", "tools", ["slug"])
    op.create_index("ix_tools_created_at", "tools", ["created_at"])

    # -- tool_versions -----------------------------------------------------
    op.create_table(
        "tool_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "tool_id",
            sa.String(36),
            sa.ForeignKey("tools.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_label", sa.String(50), nullable=False),
        sa.Column("install_manifest_json", _JSONB, nullable=True),
        sa.Column("command_template", sa.Text, nullable=True),
        sa.Column("compatibility_notes", sa.Text, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_tool_versions_tool_id", "tool_versions", ["tool_id"])
    op.create_index("ix_tool_versions_created_at", "tool_versions", ["created_at"])

    # -- jobs --------------------------------------------------------------
    op.create_table(
        "jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("public_id", sa.String(12), nullable=False, unique=True),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "tool_id",
            sa.String(36),
            sa.ForeignKey("tools.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "tool_version_id",
            sa.String(36),
            sa.ForeignKey("tool_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("submit_source", sa.String(50), nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("queued_at", _TSTZ, nullable=True),
        sa.Column("started_at", _TSTZ, nullable=True),
        sa.Column("finished_at", _TSTZ, nullable=True),
        sa.Column("cancelled_at", _TSTZ, nullable=True),
        sa.Column("timeout_seconds", sa.Integer, nullable=True),
        sa.Column("retry_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("working_directory", sa.Text, nullable=True),
        sa.Column("exit_code", sa.Integer, nullable=True),
        sa.Column("failure_reason", sa.Text, nullable=True),
        sa.Column("scheduler_name", sa.String(100), nullable=True),
        sa.Column("runner_host", sa.String(200), nullable=True),
        sa.Column("seashells_session_url", sa.Text, nullable=True),
        sa.CheckConstraint(
            "status IN ('pending','queued','running','succeeded','failed','cancelled','timed_out')",
            name="ck_jobs_status",
        ),
    )
    op.create_index("ix_jobs_public_id", "jobs", ["public_id"])
    op.create_index("ix_jobs_user_id", "jobs", ["user_id"])
    op.create_index("ix_jobs_tool_id", "jobs", ["tool_id"])
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_created_at", "jobs", ["created_at"])

    # -- job_inputs --------------------------------------------------------
    op.create_table(
        "job_inputs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("input_json", _JSONB, nullable=True),
        sa.Column("normalized_cli_args_json", _JSONB, nullable=True),
        sa.Column("uploaded_input_manifest_json", _JSONB, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_job_inputs_job_id", "job_inputs", ["job_id"])

    # -- job_events --------------------------------------------------------
    op.create_table(
        "job_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=True),
        sa.Column("message", sa.Text, nullable=True),
        sa.Column("payload_json", _JSONB, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.CheckConstraint(
            "level IN ('debug', 'info', 'warn', 'error')", name="ck_job_events_level"
        ),
    )
    op.create_index("ix_job_events_job_id", "job_events", ["job_id"])
    op.create_index("ix_job_events_created_at", "job_events", ["created_at"])

    # -- job_logs ----------------------------------------------------------
    op.create_table(
        "job_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("stream_type", sa.String(10), nullable=False),
        sa.Column("chunk_index", sa.Integer, nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.CheckConstraint(
            "stream_type IN ('stdout', 'stderr', 'system')",
            name="ck_job_logs_stream_type",
        ),
    )
    op.create_index("ix_job_logs_job_id", "job_logs", ["job_id"])
    op.create_index("ix_job_logs_created_at", "job_logs", ["created_at"])

    # -- job_results -------------------------------------------------------
    op.create_table(
        "job_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("summary_json", _JSONB, nullable=True),
        sa.Column("metrics_json", _JSONB, nullable=True),
        sa.Column("result_json", _JSONB, nullable=True),
        sa.Column("completed_successfully", sa.Boolean, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("updated_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_job_results_job_id", "job_results", ["job_id"])

    # -- artifacts ---------------------------------------------------------
    op.create_table(
        "artifacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("logical_name", sa.String(200), nullable=True),
        sa.Column("storage_backend", sa.String(20), nullable=False, server_default="local"),
        sa.Column("storage_key", sa.Text, nullable=True),
        sa.Column("file_name", sa.String(500), nullable=True),
        sa.Column("mime_type", sa.String(100), nullable=True),
        sa.Column("size_bytes", sa.BigInteger, nullable=True),
        sa.Column("sha256", sa.String(64), nullable=True),
        sa.Column("is_primary", sa.Boolean, nullable=False, server_default="0"),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_artifacts_job_id", "artifacts", ["job_id"])
    op.create_index("ix_artifacts_created_at", "artifacts", ["created_at"])

    # -- app_settings ------------------------------------------------------
    op.create_table(
        "app_settings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("value_json", _JSONB, nullable=True),
        sa.Column("updated_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_app_settings_key", "app_settings", ["key"])

    # -- user_preferences --------------------------------------------------
    op.create_table(
        "user_preferences",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("theme", sa.String(10), nullable=False, server_default="system"),
        sa.Column("accent_color", sa.String(20), nullable=False, server_default="turquoise"),
        sa.Column("particles_enabled", sa.Boolean, nullable=False, server_default="1"),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("updated_at", _TSTZ, server_default=sa.func.now()),
        sa.CheckConstraint(
            "theme IN ('light', 'dark', 'system')", name="ck_user_preferences_theme"
        ),
    )
    op.create_index("ix_user_preferences_user_id", "user_preferences", ["user_id"])


def downgrade() -> None:
    op.drop_table("user_preferences")
    op.drop_table("app_settings")
    op.drop_table("artifacts")
    op.drop_table("job_results")
    op.drop_table("job_logs")
    op.drop_table("job_events")
    op.drop_table("job_inputs")
    op.drop_table("jobs")
    op.drop_table("tool_versions")
    op.drop_table("tools")
    op.drop_table("users")
