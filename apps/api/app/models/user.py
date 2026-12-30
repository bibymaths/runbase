"""User ORM model."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, CheckConstraint, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.types import UTCDateTime

from .base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        # A plain index next to the unique constraint, as in the migration.
        Index("ix_users_email", "email"),
        CheckConstraint("role IN ('admin', 'user', 'viewer')", name="ck_users_role"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), nullable=False, server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    jobs: Mapped[list[Job]] = relationship("Job", back_populates="user")  # noqa: F821
    preferences: Mapped[UserPreference | None] = relationship(  # noqa: F821
        "UserPreference", back_populates="user", uselist=False
    )
