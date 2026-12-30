"""audit log of the API's writes

Revision ID: 0002_audit_log
Revises: 0001_baseline
Create Date: 2026-12-30

One row for every write made through the API, with the user who made it
(#27).
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "0002_audit_log"
down_revision: str | None = "0001_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSONB = pg.JSONB().with_variant(sa.JSON(), "sqlite")
_TSTZ = pg.TIMESTAMP(timezone=True).with_variant(sa.DateTime(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("created_at", _TSTZ, server_default=sa.func.now()),
        sa.Column("user_email", sa.String(320), nullable=False),
        sa.Column("user_role", sa.String(10), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=True),
        sa.Column("entity_id", sa.String(200), nullable=True),
        sa.Column("detail_json", _JSONB, nullable=True),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_user_email", "audit_logs", ["user_email"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
