"""Artifact routes — metadata lookup and file download."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_admin, require_user
from app.core.config import settings
from app.db.session import get_db
from app.models.artifact import Artifact
from app.schemas.artifact import ArtifactRead
from app.schemas.common import SuccessResponse
from app.services import audit_service

# Reading and downloading need a login; deleting needs an admin.
router = APIRouter(prefix="/artifacts", tags=["artifacts"], dependencies=[Depends(require_user)])


def _get_artifact_or_404(artifact_id: str, db: Session) -> Artifact:
    artifact = db.query(Artifact).filter(Artifact.id == artifact_id).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found.")
    return artifact


@router.get(
    "/{artifact_id}",
    response_model=ArtifactRead,
    summary="Get artifact metadata",
    responses={404: {"description": "Artifact not found"}},
)
def get_artifact(artifact_id: str, db: Session = Depends(get_db)) -> ArtifactRead:
    """Return the metadata record for a single artifact."""
    artifact = _get_artifact_or_404(artifact_id, db)
    return ArtifactRead.model_validate(artifact)


@router.get(
    "/{artifact_id}/download",
    summary="Download artifact file",
    responses={
        200: {"description": "Binary file response"},
        404: {"description": "Artifact not found or file missing from storage"},
    },
)
def download_artifact(artifact_id: str, db: Session = Depends(get_db)) -> FileResponse:
    """Download the raw file associated with an artifact."""
    artifact = _get_artifact_or_404(artifact_id, db)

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


@router.delete(
    "/{artifact_id}",
    response_model=SuccessResponse,
    summary="Delete an artifact",
    responses={404: {"description": "Artifact not found"}},
)
def delete_artifact(
    artifact_id: str, db: Session = Depends(get_db), user: Principal = Depends(require_admin)
) -> SuccessResponse:
    """Delete an artifact record from the database.

    The physical file on disk is *not* removed; use storage management tools
    for that. Only the database record and its association to the job are removed.
    """
    artifact = _get_artifact_or_404(artifact_id, db)
    db.delete(artifact)
    db.commit()
    audit_service.record(
        db, user, "artifact.delete", "artifact", artifact_id, {"file_name": artifact.file_name}
    )
    return SuccessResponse(message="Artifact deleted.")
