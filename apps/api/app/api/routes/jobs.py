"""Job routes — delegates to job_service for business logic."""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import AlgoCellError
from app.db.session import get_db
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent, JobInput, JobResult
from app.schemas.artifact import ArtifactRead
from app.schemas.common import Page, PageMeta, SuccessResponse
from app.schemas.job import (
    JobCancel,
    JobCreate,
    JobEventRead,
    JobInputRead,
    JobLogRead,
    JobRead,
    JobResultRead,
    JobSummary,
)
from app.services import job_service, log_service

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_job_or_404(public_id: str, db: Session) -> Job:
    job = job_service.get_job_detail(db, public_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get("", response_model=Page[JobSummary])
def list_jobs(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status: str | None = Query(None),
    tool_id: str | None = Query(None),
    sort: str = Query("created_at"),
    order: str = Query("desc"),
    db: Session = Depends(get_db),
) -> Page[JobSummary]:
    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    if tool_id:
        q = q.filter(Job.tool_id == tool_id)

    total = q.with_entities(func.count(Job.id)).scalar() or 0

    sort_col = getattr(Job, sort, Job.created_at)
    if order == "asc":
        q = q.order_by(sort_col.asc())
    else:
        q = q.order_by(sort_col.desc())

    rows = q.offset((page - 1) * per_page).limit(per_page).all()
    return Page(
        items=[JobSummary.model_validate(r) for r in rows],
        meta=PageMeta(
            page=page,
            per_page=per_page,
            total=total,
            total_pages=max(1, math.ceil(total / per_page)),
        ),
    )


@router.post("", response_model=JobRead, status_code=201)
def submit_job(body: JobCreate, db: Session = Depends(get_db)) -> JobRead:
    try:
        job = job_service.submit_job(
            db=db,
            tool_slug=body.tool_slug,
            input_json=body.input_json,
            submit_source=body.submit_source,
            timeout_seconds=body.timeout_seconds,
            tool_version_id=body.tool_version_id,
        )
    except AlgoCellError:
        raise
    return JobRead.model_validate(job)


@router.get("/{public_id}", response_model=JobRead)
def get_job(public_id: str, db: Session = Depends(get_db)) -> JobRead:
    job = _get_job_or_404(public_id, db)
    return JobRead.model_validate(job)


@router.post("/{public_id}/cancel", response_model=SuccessResponse)
def cancel_job(
    public_id: str,
    body: JobCancel | None = None,
    db: Session = Depends(get_db),
) -> SuccessResponse:
    reason = body.reason if body else None
    try:
        job_service.cancel_job(db, public_id, reason=reason)
    except AlgoCellError:
        raise
    return SuccessResponse(message="Job cancelled.")


@router.post("/{public_id}/retry", response_model=JobRead, status_code=201)
def retry_job(public_id: str, db: Session = Depends(get_db)) -> JobRead:
    try:
        new_job = job_service.retry_job(db, public_id)
    except AlgoCellError:
        raise
    return JobRead.model_validate(new_job)


@router.get("/{public_id}/inputs", response_model=list[JobInputRead])
def get_job_inputs(public_id: str, db: Session = Depends(get_db)) -> list[JobInputRead]:
    job = _get_job_or_404(public_id, db)
    rows = db.query(JobInput).filter(JobInput.job_id == job.id).all()
    return [JobInputRead.model_validate(r) for r in rows]


@router.get("/{public_id}/results", response_model=JobResultRead | None)
def get_job_results(public_id: str, db: Session = Depends(get_db)) -> JobResultRead | None:
    job = _get_job_or_404(public_id, db)
    result = db.query(JobResult).filter(JobResult.job_id == job.id).first()
    if not result:
        return None
    return JobResultRead.model_validate(result)


@router.get("/{public_id}/artifacts", response_model=list[ArtifactRead])
def get_job_artifacts(public_id: str, db: Session = Depends(get_db)) -> list[ArtifactRead]:
    job = _get_job_or_404(public_id, db)
    rows = db.query(Artifact).filter(Artifact.job_id == job.id).all()
    return [ArtifactRead.model_validate(r) for r in rows]


@router.get("/{public_id}/logs", response_model=list[JobLogRead])
def get_job_logs(
    public_id: str,
    stream: str | None = Query(None),
    after_chunk: int | None = Query(None),
    db: Session = Depends(get_db),
) -> list[JobLogRead]:
    job = _get_job_or_404(public_id, db)
    rows = log_service.get_logs(db, job.id, stream_type=stream, after_chunk=after_chunk)
    return [JobLogRead.model_validate(r) for r in rows]


@router.get("/{public_id}/events", response_model=list[JobEventRead])
def get_job_events(public_id: str, db: Session = Depends(get_db)) -> list[JobEventRead]:
    job = _get_job_or_404(public_id, db)
    rows = (
        db.query(JobEvent)
        .filter(JobEvent.job_id == job.id)
        .order_by(JobEvent.created_at)
        .all()
    )
    return [JobEventRead.model_validate(r) for r in rows]
