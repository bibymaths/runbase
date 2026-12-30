"""sweeps: groups of jobs over a grid of inputs

Revision ID: 0005_sweeps
Revises: 0004_env_script_install_mode
Create Date: 2026-12-30

A sweep runs one tool over a grid of inputs as a group of jobs (#56).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0005_sweeps"
down_revision: str | None = "0004_env_script_install_mode"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = pg.JSONB().with_variant(sa.JSON(), "sqlite")
_TSTZ = pg.TIMESTAMP(timezone=True).with_variant(sa.DateTime(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "sweeps",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("public_id", sa.String(12), nullable=False, unique=True),
        sa.Column("name", sa.String(200), nullable=True),
        sa.Column(
            "tool_id",
            sa.String(36),
            sa.ForeignKey("tools.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("spec_json", _JSONB, nullable=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
    )
    op.create_index("ix_sweeps_tool_id", "sweeps", ["tool_id"])
    op.create_index("ix_sweeps_user_id", "sweeps", ["user_id"])
    op.create_index("ix_sweeps_created_at", "sweeps", ["created_at"])
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("sweep_id", sa.String(36), nullable=True))
        batch.create_foreign_key(
            "fk_jobs_sweep_id_sweeps", "sweeps", ["sweep_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_jobs_sweep_id", ["sweep_id"])


def downgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.drop_index("ix_jobs_sweep_id")
        batch.drop_constraint("fk_jobs_sweep_id_sweeps", type_="foreignkey")
        batch.drop_column("sweep_id")
    op.drop_table("sweeps")
