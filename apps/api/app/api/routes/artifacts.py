"""Artifact routes — metadata lookup and file download."""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_admin, require_user
from app.db.session import get_db
from app.models.artifact import Artifact
from app.schemas.artifact import ArtifactRead
from app.schemas.common import SuccessResponse
from app.services import audit_service
from app.storage import get_storage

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
def download_artifact(artifact_id: str, db: Session = Depends(get_db)) -> StreamingResponse:
    """Download the raw file associated with an artifact, from the configured storage."""
    artifact = _get_artifact_or_404(artifact_id, db)

    if not artifact.storage_key:
        raise HTTPException(status_code=404, detail="Artifact has no storage key.")
    try:
        body = get_storage().open(artifact.storage_key)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Artifact file missing from storage.") from None

    def chunks():
        try:
            while chunk := body.read(64 * 1024):
                yield chunk
        finally:
            body.close()

    name = artifact.file_name or artifact.logical_name or "download"
    return StreamingResponse(
        chunks(),
        media_type=artifact.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"},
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
    """Delete an artifact: its record and its stored file."""
    artifact = _get_artifact_or_404(artifact_id, db)
    if artifact.storage_key:
        get_storage().delete(artifact.storage_key)
    db.delete(artifact)
    db.commit()
    audit_service.record(
        db, user, "artifact.delete", "artifact", artifact_id, {"file_name": artifact.file_name}
    )
    return SuccessResponse(message="Artifact deleted.")
