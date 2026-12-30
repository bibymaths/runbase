"""A sweep: a group of jobs for one tool over a grid of inputs (#56)."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.types import JSONB, UTCDateTime

from .base import Base


class Sweep(Base):
    __tablename__ = "sweeps"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    public_id: Mapped[str] = mapped_column(String(12), unique=True, nullable=False)
    name: Mapped[str | None] = mapped_column(String(200))
    tool_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tools.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    # What was asked for: the fixed inputs and the grid or the input sets.
    spec_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )
