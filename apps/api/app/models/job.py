"""Job-related ORM models."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


def _short_id() -> str:
    """Generate an 8-character hex public identifier (32-bit keyspace).

    Sufficient for moderate job volumes; for very high throughput,
    consider a collision-resistant library like nanoid.
    """
    return uuid4().hex[:8]


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    public_id: Mapped[str] = mapped_column(
        String(12), unique=True, nullable=False, default=_short_id
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL")
    )
    tool_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tools.id", ondelete="RESTRICT"), nullable=False
    )
    tool_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("tool_versions.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pending")
    submit_source: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())
    queued_at: Mapped[str | None] = mapped_column(String)
    started_at: Mapped[str | None] = mapped_column(String)
    finished_at: Mapped[str | None] = mapped_column(String)
    cancelled_at: Mapped[str | None] = mapped_column(String)
    timeout_seconds: Mapped[int | None] = mapped_column(Integer)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    working_directory: Mapped[str | None] = mapped_column(Text)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    scheduler_name: Mapped[str | None] = mapped_column(String(100))
    runner_host: Mapped[str | None] = mapped_column(String(200))
    seashells_session_url: Mapped[str | None] = mapped_column(Text)

    # Relationships
    user: Mapped[User | None] = relationship("User", back_populates="jobs")  # noqa: F821
    tool: Mapped[Tool] = relationship("Tool", back_populates="jobs")  # noqa: F821
    inputs: Mapped[list[JobInput]] = relationship("JobInput", back_populates="job")
    events: Mapped[list[JobEvent]] = relationship("JobEvent", back_populates="job")
    logs: Mapped[list[JobLog]] = relationship("JobLog", back_populates="job")
    result: Mapped[JobResult | None] = relationship(
        "JobResult", back_populates="job", uselist=False
    )
    artifacts: Mapped[list[Artifact]] = relationship(  # noqa: F821
        "Artifact", back_populates="job"
    )


class JobInput(Base):
    __tablename__ = "job_inputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    input_json: Mapped[dict | None] = mapped_column(JSON)
    normalized_cli_args_json: Mapped[dict | None] = mapped_column(JSON)
    uploaded_input_manifest_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="inputs")


class JobEvent(Base):
    __tablename__ = "job_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    event_type: Mapped[str | None] = mapped_column(String(50))
    message: Mapped[str | None] = mapped_column(Text)
    payload_json: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="events")


class JobLog(Base):
    __tablename__ = "job_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    stream_type: Mapped[str] = mapped_column(String(10), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="logs")


class JobResult(Base):
    __tablename__ = "job_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary_json: Mapped[dict | None] = mapped_column(JSON)
    metrics_json: Mapped[dict | None] = mapped_column(JSON)
    result_json: Mapped[dict | None] = mapped_column(JSON)
    completed_successfully: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[str] = mapped_column(String, server_default=func.now())
    updated_at: Mapped[str] = mapped_column(String, server_default=func.now(), onupdate=func.now())

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="result")
