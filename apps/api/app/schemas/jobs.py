"""Pydantic schemas for alignment jobs."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class JobCreate(BaseModel):
    job_type: str  # global | local | lcs
    sequence_a: str
    sequence_b: str
    params: dict[str, str] = {}


class JobParamRead(BaseModel):
    key: str
    value: str

    model_config = {"from_attributes": True}


class JobLogRead(BaseModel):
    sequence: int
    level: str
    message: str
    created_at: datetime

    model_config = {"from_attributes": True}


class JobOutputRead(BaseModel):
    id: str
    filename: str
    storage_path: str | None
    content_type: str | None
    size_bytes: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class JobRead(BaseModel):
    id: str
    job_type: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobDetail(JobRead):
    params: list[JobParamRead] = []
    logs: list[JobLogRead] = []
    outputs: list[JobOutputRead] = []
