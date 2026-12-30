"""AppSetting and UserPreference ORM models."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import JSON, Boolean, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    value_json: Mapped[dict | None] = mapped_column(JSON)
    updated_at: Mapped[str] = mapped_column(String, server_default=func.now(), onupdate=func.now())


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    theme: Mapped[str] = mapped_column(String(10), nullable=False, server_default="system")
    accent_color: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="turquoise"
    )
    particles_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(String, server_default=func.now(), onupdate=func.now())

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="preferences")  # noqa: F821
