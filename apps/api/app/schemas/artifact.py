"""Artifact Pydantic schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    category: str | None = Field(None, description="Artifact category, e.g. 'output', 'report'.")
    logical_name: str | None = Field(None, description="Logical name from the output schema.")
    storage_backend: str = Field("local", description="Storage backend: 'local' or 's3'.")
    storage_key: str | None = Field(None, description="Path relative to storage root.")
    file_name: str | None = Field(None, description="Original filename as uploaded or generated.")
    mime_type: str | None = Field(None, description="MIME type detected at registration time.")
    size_bytes: int | None = Field(None, description="File size in bytes.")
    sha256: str | None = Field(None, description="SHA-256 hex digest of the file.")
    is_primary: bool = Field(False, description="Whether this is the primary result artifact.")
    created_at: datetime | None = None
    download_url: str | None = Field(None, description="Convenience URL to download this artifact.")


class ArtifactUpload(BaseModel):
    """Metadata accompanying a direct artifact registration."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "category": "output",
                "logical_name": "alignment_result",
                "is_primary": True,
            }
        }
    )

    category: str = Field(..., description="Artifact category, e.g. 'output', 'report', 'log'.")
    logical_name: str = Field(..., description="Logical name used by the job's output schema.")
    is_primary: bool = Field(False, description="Mark as the primary result artifact.")
