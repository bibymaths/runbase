"""Tool and ToolVersion ORM models."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.types import JSONB, UTCDateTime

from .base import Base


class Tool(Base):
    __tablename__ = "tools"
    __table_args__ = (
        # A plain index next to the unique constraint, as in the migration.
        Index("ix_tools_slug", "slug"),
        CheckConstraint(
            "install_mode IN ('submodule', 'pypi', 'binary', 'env-script', 'executable')",
            name="ck_tools_install_mode",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    runtime_type: Mapped[str] = mapped_column(String(20), nullable=False)
    install_mode: Mapped[str] = mapped_column(String(20), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(Text)
    package_name: Mapped[str | None] = mapped_column(String(200))
    executable_path: Mapped[str | None] = mapped_column(Text)
    # env-script: python (default), Rscript or julia.
    interpreter: Mapped[str | None] = mapped_column(String(40))
    entrypoint: Mapped[str | None] = mapped_column(Text)
    version: Mapped[str | None] = mapped_column(String(50))
    default_command_template: Mapped[str | None] = mapped_column(Text)
    input_schema_json: Mapped[dict | None] = mapped_column(JSONB)
    output_schema_json: Mapped[dict | None] = mapped_column(JSONB)
    artifact_rules_json: Mapped[dict | None] = mapped_column(JSONB)
    resource_defaults_json: Mapped[dict | None] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="1")
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    versions: Mapped[list[ToolVersion]] = relationship("ToolVersion", back_populates="tool")
    jobs: Mapped[list[Job]] = relationship("Job", back_populates="tool")  # noqa: F821


class ToolVersion(Base):
    __tablename__ = "tool_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tool_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_label: Mapped[str] = mapped_column(String(50), nullable=False)
    install_manifest_json: Mapped[dict | None] = mapped_column(JSONB)
    command_template: Mapped[str | None] = mapped_column(Text)
    compatibility_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )

    # Relationships
    tool: Mapped[Tool] = relationship("Tool", back_populates="versions")
