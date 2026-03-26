"""Job Pydantic schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    public_id: str
    user_id: str | None = None
    tool_id: str
    tool_version_id: str | None = None
    status: str = "pending"
    submit_source: str | None = None
    created_at: str | None = None
    queued_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    cancelled_at: str | None = None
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
    created_at: str | None = None
    finished_at: str | None = None


class JobCreate(BaseModel):
    tool_slug: str
    tool_version_id: str | None = None
    input_json: dict[str, Any] | None = None
    submit_source: str | None = "api"
    timeout_seconds: int | None = None


class JobCancel(BaseModel):
    reason: str | None = None


class JobEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    level: str
    event_type: str | None = None
    message: str | None = None
    payload_json: dict[str, Any] | None = None
    created_at: str | None = None


class JobLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    stream_type: str
    chunk_index: int
    content: str | None = None
    created_at: str | None = None


class JobResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    summary_json: dict[str, Any] | None = None
    metrics_json: dict[str, Any] | None = None
    result_json: dict[str, Any] | None = None
    completed_successfully: bool | None = None
    created_at: str | None = None
    updated_at: str | None = None


class JobInputRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    input_json: dict[str, Any] | None = None
    normalized_cli_args_json: dict[str, Any] | None = None
    uploaded_input_manifest_json: dict[str, Any] | None = None
    created_at: str | None = None
