"""the scheduler's own job id (SLURM)

Revision ID: 0003_scheduler_job_id
Revises: 0002_audit_log
Create Date: 2026-12-30

The SLURM job id that sbatch returns, so the worker can poll and cancel it
(#28).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_scheduler_job_id"
down_revision: str | None = "0002_audit_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.add_column(sa.Column("scheduler_job_id", sa.String(100), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("jobs") as batch:
        batch.drop_column("scheduler_job_id")
