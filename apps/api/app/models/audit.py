"""Audit log: one row for every write made through the API."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.types import JSONB, UTCDateTime

from .base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )
    # Who: the user's email (kept when the user is deleted), and their role then.
    user_email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    user_role: Mapped[str] = mapped_column(String(10), nullable=False)
    # What: e.g. "job.submit", on which record.
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(50))
    entity_id: Mapped[str | None] = mapped_column(String(200))
    detail_json: Mapped[dict | None] = mapped_column(JSONB)
