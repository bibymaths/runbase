"""job dependencies: pipelines of jobs

Revision ID: 0006_job_dependencies
Revises: 0005_sweeps
Create Date: 2026-12-30

A job can wait for other jobs to succeed and get their outputs (#57).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_job_dependencies"
down_revision: str | None = "0005_sweeps"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "job_dependencies",
        sa.Column(
            "job_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "depends_on_id",
            sa.String(36),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("alias", sa.String(120), nullable=False),
    )
    op.create_index("ix_job_dependencies_depends_on_id", "job_dependencies", ["depends_on_id"])


def downgrade() -> None:
    op.drop_table("job_dependencies")
