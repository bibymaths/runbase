"""User ORM model."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import Boolean, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(10), nullable=False, server_default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(String, server_default=func.now(), onupdate=func.now())

    # Relationships
    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="user")  # noqa: F821
    preferences: Mapped["UserPreference | None"] = relationship(  # noqa: F821
        "UserPreference", back_populates="user", uselist=False
    )
