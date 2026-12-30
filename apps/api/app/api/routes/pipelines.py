"""Pipeline routes: jobs that wait for each other (#57)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_user
from app.db.session import get_db
from app.schemas.job import PipelineCreate, PipelineRead
from app.services import audit_service, pipeline_service

router = APIRouter(prefix="/pipelines", tags=["pipelines"], dependencies=[Depends(require_user)])


@router.post("", response_model=PipelineRead, status_code=201, summary="Submit a pipeline")
def create_pipeline(
    body: PipelineCreate, db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> PipelineRead:
    """Create every step's job: each waits for the steps in its ``after`` and gets
    their outputs in ``${workdir}/inputs/<step>/``. Checked first: unique names,
    known steps, no cycle, and each step's inputs against its tool's schema."""
    jobs = pipeline_service.create(db, body, user.id)
    ids = {name: job.public_id for name, job in jobs.items()}
    audit_service.record(db, user, "pipeline.submit", "job", None, {"jobs": ids})
    return PipelineRead(jobs=ids)
