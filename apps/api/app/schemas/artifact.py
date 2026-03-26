"""Artifact Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    category: str | None = None
    logical_name: str | None = None
    storage_backend: str = "local"
    storage_key: str | None = None
    file_name: str | None = None
    mime_type: str | None = None
    size_bytes: int | None = None
    sha256: str | None = None
    is_primary: bool = False
    created_at: str | None = None
