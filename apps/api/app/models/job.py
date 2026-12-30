"""Job-related ORM models."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.types import JSONB, UTCDateTime

from .base import Base


def _short_id() -> str:
    """Generate an 8-character hex public identifier (32-bit keyspace).

    Sufficient for moderate job volumes; for very high throughput,
    consider a collision-resistant library like nanoid.
    """
    return uuid4().hex[:8]


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        # A plain index next to the unique constraint, as in the migration.
        Index("ix_jobs_public_id", "public_id"),
        CheckConstraint(
            "status IN ('pending','queued','running','succeeded','failed','cancelled','timed_out')",
            name="ck_jobs_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    public_id: Mapped[str] = mapped_column(
        String(12), unique=True, nullable=False, default=_short_id
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    tool_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tools.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    tool_version_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("tool_versions.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="pending", index=True
    )
    submit_source: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )
    queued_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    cancelled_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    timeout_seconds: Mapped[int | None] = mapped_column(Integer)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    working_directory: Mapped[str | None] = mapped_column(Text)
    exit_code: Mapped[int | None] = mapped_column(Integer)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    scheduler_name: Mapped[str | None] = mapped_column(String(100))
    # The sweep the job belongs to, if any (#56).
    sweep_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("sweeps.id", ondelete="SET NULL"), index=True
    )
    # The scheduler's own id for the job, e.g. the SLURM job id from sbatch.
    scheduler_job_id: Mapped[str | None] = mapped_column(String(100))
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
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    input_json: Mapped[dict | None] = mapped_column(JSONB)
    normalized_cli_args_json: Mapped[dict | None] = mapped_column(JSONB)
    uploaded_input_manifest_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime | None] = mapped_column(UTCDateTime, server_default=func.now())

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="inputs")


class JobEvent(Base):
    __tablename__ = "job_events"
    __table_args__ = (
        CheckConstraint("level IN ('debug', 'info', 'warn', 'error')", name="ck_job_events_level"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    level: Mapped[str] = mapped_column(String(10), nullable=False)
    event_type: Mapped[str | None] = mapped_column(String(50))
    message: Mapped[str | None] = mapped_column(Text)
    payload_json: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="events")


class JobLog(Base):
    __tablename__ = "job_logs"
    __table_args__ = (
        CheckConstraint(
            "stream_type IN ('stdout', 'stderr', 'system')", name="ck_job_logs_stream_type"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stream_type: Mapped[str] = mapped_column(String(10), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), index=True
    )

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="logs")


class JobResult(Base):
    __tablename__ = "job_results"
    __table_args__ = (
        # A plain index next to the unique constraint, as in the migration.
        Index("ix_job_results_job_id", "job_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary_json: Mapped[dict | None] = mapped_column(JSONB)
    metrics_json: Mapped[dict | None] = mapped_column(JSONB)
    result_json: Mapped[dict | None] = mapped_column(JSONB)
    completed_successfully: Mapped[bool | None] = mapped_column(Boolean)
    created_at: Mapped[datetime | None] = mapped_column(UTCDateTime, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    job: Mapped[Job] = relationship("Job", back_populates="result")


class JobDependency(Base):
    """A job waits for another to succeed, and gets its outputs (#57)."""

    __tablename__ = "job_dependencies"

    job_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True
    )
    depends_on_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    # The folder under the job's inputs/ that gets the dependency's artifacts:
    # its step name in a pipeline, else its public id.
    alias: Mapped[str] = mapped_column(String(120), nullable=False)
