"""Artifact management service — register, query, and resolve artifact files."""

from __future__ import annotations

import hashlib
import mimetypes
import shutil
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import NotFoundError, StorageError
from app.models.artifact import Artifact


def _storage_root() -> Path:
    return Path(settings.artifact_storage_root)


def _artifacts_dir() -> Path:
    d = _storage_root() / "artifacts"
    d.mkdir(parents=True, exist_ok=True)
    return d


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
    """Copy a file into managed storage and create a DB record.

    Computes sha256 and file size from the source file, copies it
    under ``artifact_storage_root/artifacts/<uuid>/<filename>``,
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
    dest_dir = _artifacts_dir() / artifact_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_file = dest_dir / src.name

    try:
        shutil.copy2(str(src), str(dest_file))
    except OSError as exc:
        raise StorageError(f"Failed to copy artifact: {exc}") from exc

    # storage_key is the path relative to artifact_storage_root
    storage_key = f"artifacts/{artifact_id}/{src.name}"

    artifact = Artifact(
        id=artifact_id,
        job_id=job_id,
        category=category,
        logical_name=logical_name,
        storage_backend="local",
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
    return (
        db.query(Artifact)
        .filter(Artifact.job_id == job_id)
        .order_by(Artifact.created_at)
        .all()
    )


def get_artifact_path(artifact: Artifact) -> str:
    """Resolve the full filesystem path for an artifact's stored file."""
    if not artifact.storage_key:
        raise NotFoundError("Artifact has no storage key.")
    full_path = _storage_root() / artifact.storage_key
    return str(full_path)
