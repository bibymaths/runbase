"""Artifact management service — register, query, and resolve artifact files."""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import StorageError
from app.models.artifact import Artifact
from app.storage import get_storage


def _compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _guess_mime(file_path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(file_path))
    return mime or "application/octet-stream"


def register_artifact(
    db: Session,
    job_id: str,
    file_path: str | Path,
    category: str,
    logical_name: str,
    is_primary: bool = False,
) -> Artifact:
    """Copy a file into the configured storage and create a DB record.

    Computes sha256 and file size from the source file, stores it under the
    key ``artifacts/<uuid>/<filename>`` (local files or S3, STORAGE_BACKEND),
    and returns the newly created Artifact row.
    """
    src = Path(file_path)
    if not src.exists():
        raise StorageError(f"Source file does not exist: {src}")

    sha256 = _compute_sha256(src)
    size_bytes = src.stat().st_size
    mime_type = _guess_mime(src)

    # Storage layout: artifacts/<artifact_uuid>/<original_filename>
    artifact_id = str(uuid4())
    storage_key = f"artifacts/{artifact_id}/{src.name}"
    try:
        with open(src, "rb") as fh:
            get_storage().put(storage_key, fh)
    except (OSError, ValueError) as exc:
        raise StorageError(f"Failed to store artifact: {exc}") from exc

    artifact = Artifact(
        id=artifact_id,
        job_id=job_id,
        category=category,
        logical_name=logical_name,
        storage_backend=settings.storage_backend,
        storage_key=storage_key,
        file_name=src.name,
        mime_type=mime_type,
        size_bytes=size_bytes,
        sha256=sha256,
        is_primary=is_primary,
    )
    db.add(artifact)
    db.commit()
    db.refresh(artifact)
    return artifact


def get_artifact(db: Session, artifact_id: str) -> Artifact | None:
    """Fetch an artifact record by primary key."""
    return db.query(Artifact).filter(Artifact.id == artifact_id).first()


def list_job_artifacts(db: Session, job_id: str) -> list[Artifact]:
    """Return all artifacts belonging to a job."""
    return db.query(Artifact).filter(Artifact.job_id == job_id).order_by(Artifact.created_at).all()
