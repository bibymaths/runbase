"""Job Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    public_id: str = Field(..., description="Short 8-character public handle, e.g. 'a1b2c3d4'.")
    user_id: str | None = None
    sweep_id: str | None = Field(None, description="The sweep the job belongs to, if any.")
    tool_id: str
    tool_version_id: str | None = None
    status: str = Field("pending", description="Current lifecycle status.")
    submit_source: str | None = Field(
        None, description="How the job was submitted: 'api', 'retry', 'cli'."
    )
    created_at: datetime | None = None
    queued_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    cancelled_at: datetime | None = None
    timeout_seconds: int | None = None
    retry_count: int = 0
    working_directory: str | None = None
    exit_code: int | None = None
    failure_reason: str | None = None
    scheduler_name: str | None = None
    runner_host: str | None = None
    seashells_session_url: str | None = None


class JobSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    public_id: str
    tool_id: str
    status: str
    submit_source: str | None = None
    created_at: datetime | None = None
    finished_at: datetime | None = None


class JobCreate(BaseModel):
    """Payload to submit a new job."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "tool_slug": "blastn-2.14",
                "input_json": {"query_fasta": ">seq1\nACGTACGT", "database": "nt"},
                "submit_source": "api",
                "timeout_seconds": 600,
            }
        }
    )

    tool_slug: str = Field(..., description="Slug of the tool to run.")
    depends_on: list[str] | None = Field(
        None, description="Public ids of jobs this one waits for; it gets their outputs."
    )
    tool_version_id: str | None = Field(
        None, description="Pin to a specific tool version (optional)."
    )
    input_json: dict[str, Any] | None = Field(
        None, description="Freeform input parameters for the tool."
    )
    submit_source: str | None = Field(
        "api", description="Caller identifier: 'api', 'cli', 'scheduler'."
    )
    timeout_seconds: int | None = Field(
        None,
        ge=1,
        description="Hard wall-clock timeout in seconds; at most MAX_JOB_TIMEOUT.",
    )


class JobCancel(BaseModel):
    """Optional payload for cancellation reason."""

    reason: str | None = Field(None, description="Human-readable cancellation reason.")


class JobEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    level: str = Field(..., description="Severity: 'debug', 'info', 'warn', 'error'.")
    event_type: str | None = Field(
        None, description="Dot-separated event identifier, e.g. 'job.submitted'."
    )
    message: str | None = None
    payload_json: dict[str, Any] | None = None
    created_at: datetime | None = None


class JobLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    stream_type: str = Field(..., description="Log stream: 'stdout', 'stderr', or 'system'.")
    chunk_index: int = Field(..., description="Zero-based ordered chunk index.")
    content: str | None = None
    created_at: datetime | None = None


class JobResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    summary_json: dict[str, Any] | None = Field(None, description="High-level outcome summary.")
    metrics_json: dict[str, Any] | None = Field(
        None, description="Quantitative metrics (e.g. bitscore)."
    )
    result_json: dict[str, Any] | None = Field(None, description="Full structured result payload.")
    completed_successfully: bool | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class JobInputRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    input_json: dict[str, Any] | None = None
    normalized_cli_args_json: dict[str, Any] | None = None
    uploaded_input_manifest_json: dict[str, Any] | None = None
    created_at: datetime | None = None


# Allowed status values for filtering
JobStatusFilter = Literal[
    "pending", "queued", "running", "succeeded", "failed", "cancelled", "timed_out"
]

# Allowed stream types for log filtering
StreamTypeFilter = Literal["stdout", "stderr", "system"]


class PipelineStep(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._-]+$")
    tool_slug: str
    input_json: dict[str, Any] | None = None
    after: list[str] = Field(default_factory=list, description="Steps this one waits for.")
    timeout_seconds: int | None = Field(None, ge=1)


class PipelineCreate(BaseModel):
    """Jobs that wait for each other: a small DAG of named steps."""

    steps: list[PipelineStep] = Field(..., min_length=1)


class PipelineRead(BaseModel):
    jobs: dict[str, str] = Field(..., description="Each step's job public id.")


class DependencyRead(BaseModel):
    alias: str
    job: JobSummary


class JobDependencies(BaseModel):
    depends_on: list[DependencyRead]
    needed_by: list[JobSummary]
