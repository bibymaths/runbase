"""Job routes."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent, JobInput, JobLog, JobResult
from app.models.tool import Tool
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

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_job_or_404(public_id: str, db: Session) -> Job:
    job = db.query(Job).filter(Job.public_id == public_id).first()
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
    tool = db.query(Tool).filter(Tool.slug == body.tool_slug).first()
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found.")

    job = Job(
        tool_id=tool.id,
        tool_version_id=body.tool_version_id,
        submit_source=body.submit_source,
        timeout_seconds=body.timeout_seconds,
    )
    db.add(job)
    db.flush()

    if body.input_json is not None:
        job_input = JobInput(job_id=job.id, input_json=body.input_json)
        db.add(job_input)

    # Initial event
    event = JobEvent(
        job_id=job.id,
        level="info",
        event_type="job.submitted",
        message="Job submitted via API.",
    )
    db.add(event)

    db.commit()
    db.refresh(job)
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
    job = _get_job_or_404(public_id, db)
    terminal = {"succeeded", "failed", "cancelled", "timed_out"}
    if job.status in terminal:
        raise HTTPException(status_code=409, detail="Job already in terminal state.")
    job.status = "cancelled"
    job.cancelled_at = datetime.now(timezone.utc).isoformat()
    reason = body.reason if body else None
    event = JobEvent(
        job_id=job.id,
        level="warn",
        event_type="job.cancelled",
        message=reason or "Job cancelled by user.",
    )
    db.add(event)
    db.commit()
    return SuccessResponse(message="Job cancelled.")


@router.post("/{public_id}/retry", response_model=JobRead, status_code=201)
def retry_job(public_id: str, db: Session = Depends(get_db)) -> JobRead:
    original = _get_job_or_404(public_id, db)
    if original.status not in {"failed", "cancelled", "timed_out"}:
        raise HTTPException(status_code=409, detail="Only failed/cancelled/timed_out jobs can be retried.")

    new_job = Job(
        tool_id=original.tool_id,
        tool_version_id=original.tool_version_id,
        user_id=original.user_id,
        submit_source="retry",
    )
    db.add(new_job)
    db.flush()

    # Copy inputs
    for inp in original.inputs:
        db.add(JobInput(
            job_id=new_job.id,
            input_json=inp.input_json,
            normalized_cli_args_json=inp.normalized_cli_args_json,
        ))

    event = JobEvent(
        job_id=new_job.id,
        level="info",
        event_type="job.retried",
        message=f"Retry of job {original.public_id}.",
    )
    db.add(event)

    original.retry_count = (original.retry_count or 0) + 1
    db.commit()
    db.refresh(new_job)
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
def get_job_logs(public_id: str, db: Session = Depends(get_db)) -> list[JobLogRead]:
    job = _get_job_or_404(public_id, db)
    rows = (
        db.query(JobLog)
        .filter(JobLog.job_id == job.id)
        .order_by(JobLog.chunk_index)
        .all()
    )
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
