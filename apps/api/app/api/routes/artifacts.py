"""Artifact download route."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.artifact import Artifact

router = APIRouter(prefix="/artifacts", tags=["artifacts"])


@router.get("/{artifact_id}/download")
def download_artifact(artifact_id: str, db: Session = Depends(get_db)) -> FileResponse:
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found.")

    if not artifact.storage_key:
        raise HTTPException(status_code=404, detail="Artifact has no storage key.")

    file_path = Path(settings.artifact_storage_root) / artifact.storage_key
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Artifact file missing from storage.")

    return FileResponse(
        path=str(file_path),
        filename=artifact.file_name or artifact.logical_name or "download",
        media_type=artifact.mime_type or "application/octet-stream",
    )
