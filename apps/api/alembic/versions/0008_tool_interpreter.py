"""tools.interpreter: what env-script runs the entrypoint with

Revision ID: 0008_tool_interpreter
Revises: 0007_generic_runtimes
Create Date: 2026-12-30

python (the default), Rscript or julia, for pixi projects with R or Julia (#62).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_tool_interpreter"
down_revision: str | None = "0007_generic_runtimes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tools", sa.Column("interpreter", sa.String(length=40), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tools") as batch:
        batch.drop_column("interpreter")
