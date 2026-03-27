"""Job routes — delegates to job_service for business logic."""

from __future__ import annotations

import math
import time

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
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
    JobStatusFilter,
    JobSummary,
    StreamTypeFilter,
)
from app.services import job_service, log_service

router = APIRouter(prefix="/jobs", tags=["jobs"])

# Allowed sort columns to prevent SQL injection via dynamic attribute lookup
_SORTABLE_COLUMNS = {"created_at", "started_at", "finished_at", "status", "tool_id"}


def _get_job_or_404(public_id: str, db: Session) -> Job:
    job = job_service.get_job_detail(db, public_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get(
    "",
    response_model=Page[JobSummary],
    summary="List jobs",
    description="Return a paginated, filterable list of jobs.",
)
def list_jobs(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    per_page: int = Query(20, ge=1, le=100, description="Items per page."),
    status: JobStatusFilter | None = Query(None, description="Filter by job status."),
    tool_id: str | None = Query(None, description="Filter by tool UUID."),
    sort: str = Query("created_at", description="Column to sort by."),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Sort direction."),
    db: Session = Depends(get_db),
) -> Page[JobSummary]:
    """List jobs with optional status / tool filtering and sort control."""
    if sort not in _SORTABLE_COLUMNS:
        sort = "created_at"

    q = db.query(Job)
    if status:
        q = q.filter(Job.status == status)
    if tool_id:
        q = q.filter(Job.tool_id == tool_id)

    total = q.with_entities(func.count(Job.id)).scalar() or 0

    sort_col = getattr(Job, sort, Job.created_at)
    q = q.order_by(sort_col.asc() if order == "asc" else sort_col.desc())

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


@router.post(
    "",
    response_model=JobRead,
    status_code=201,
    summary="Submit a job",
    responses={
        404: {"description": "Tool not found"},
        422: {"description": "Tool inactive or invalid input"},
    },
)
def submit_job(body: JobCreate, db: Session = Depends(get_db)) -> JobRead:
    """Submit a new computation job for the specified tool."""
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


@router.get(
    "/{public_id}",
    response_model=JobRead,
    summary="Get job detail",
    responses={404: {"description": "Job not found"}},
)
def get_job(public_id: str, db: Session = Depends(get_db)) -> JobRead:
    """Fetch the full detail record for a single job by its public ID."""
    job = _get_job_or_404(public_id, db)
    return JobRead.model_validate(job)


@router.post(
    "/{public_id}/cancel",
    response_model=SuccessResponse,
    summary="Cancel a job",
    responses={404: {"description": "Job not found"}, 409: {"description": "Job not cancellable"}},
)
def cancel_job(
    public_id: str,
    body: JobCancel | None = None,
    db: Session = Depends(get_db),
) -> SuccessResponse:
    """Cancel a pending, queued, or running job."""
    reason = body.reason if body else None
    try:
        job_service.cancel_job(db, public_id, reason=reason)
    except AlgoCellError:
        raise
    return SuccessResponse(message="Job cancelled.")


@router.post(
    "/{public_id}/retry",
    response_model=JobRead,
    status_code=201,
    summary="Retry a job",
    responses={404: {"description": "Job not found"}, 409: {"description": "Job not retryable"}},
)
def retry_job(public_id: str, db: Session = Depends(get_db)) -> JobRead:
    """Create a new job from the same inputs as a failed/cancelled/timed-out job."""
    try:
        new_job = job_service.retry_job(db, public_id)
    except AlgoCellError:
        raise
    return JobRead.model_validate(new_job)


@router.get(
    "/{public_id}/inputs",
    response_model=list[JobInputRead],
    summary="Get job inputs",
    responses={404: {"description": "Job not found"}},
)
def get_job_inputs(public_id: str, db: Session = Depends(get_db)) -> list[JobInputRead]:
    """Return all input records for the job."""
    job = _get_job_or_404(public_id, db)
    rows = db.query(JobInput).filter(JobInput.job_id == job.id).all()
    return [JobInputRead.model_validate(r) for r in rows]


@router.get(
    "/{public_id}/results",
    response_model=JobResultRead | None,
    summary="Get job result",
    responses={404: {"description": "Job not found"}},
)
def get_job_results(public_id: str, db: Session = Depends(get_db)) -> JobResultRead | None:
    """Return the result record for a completed job, or null if not yet available."""
    job = _get_job_or_404(public_id, db)
    result = db.query(JobResult).filter(JobResult.job_id == job.id).first()
    if not result:
        return None
    return JobResultRead.model_validate(result)


@router.get(
    "/{public_id}/artifacts",
    response_model=list[ArtifactRead],
    summary="List job artifacts",
    responses={404: {"description": "Job not found"}},
)
def get_job_artifacts(public_id: str, db: Session = Depends(get_db)) -> list[ArtifactRead]:
    """Return all artifact records produced by the job."""
    job = _get_job_or_404(public_id, db)
    rows = db.query(Artifact).filter(Artifact.job_id == job.id).all()
    return [ArtifactRead.model_validate(r) for r in rows]


@router.get(
    "/{public_id}/logs",
    response_model=list[JobLogRead],
    summary="Get job logs (polling)",
    description=(
        "Retrieve captured log chunks. Use `after_chunk` for incremental polling "
        "to fetch only new chunks since the last request."
    ),
    responses={404: {"description": "Job not found"}},
)
def get_job_logs(
    public_id: str,
    stream: StreamTypeFilter | None = Query(None, description="Filter to a specific stream."),
    after_chunk: int | None = Query(None, ge=0, description="Return only chunks after this index."),
    db: Session = Depends(get_db),
) -> list[JobLogRead]:
    """Return log chunks for polling-based log retrieval."""
    job = _get_job_or_404(public_id, db)
    rows = log_service.get_logs(db, job.id, stream_type=stream, after_chunk=after_chunk)
    return [JobLogRead.model_validate(r) for r in rows]


@router.get(
    "/{public_id}/logs/stream",
    summary="Stream job logs (SSE)",
    description=(
        "Server-Sent Events endpoint that streams new log chunks as they arrive. "
        "Each event is a JSON-encoded ``JobLogRead`` object. "
        "The stream terminates automatically when the job reaches a terminal state "
        "(succeeded, failed, cancelled, timed_out)."
    ),
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "SSE log stream"},
        404: {"description": "Job not found"},
    },
)
def stream_job_logs(
    public_id: str,
    stream: StreamTypeFilter | None = Query(None, description="Filter to a specific stream."),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream log chunks via Server-Sent Events (SSE).

    The client should set ``Accept: text/event-stream`` and handle reconnection.
    Each SSE ``data:`` line contains a JSON-serialised :class:`JobLogRead` object.
    A final ``event: done`` message is sent when the job finishes.
    """
    job = _get_job_or_404(public_id, db)
    job_id = job.id

    _TERMINAL = {"succeeded", "failed", "cancelled", "timed_out"}
    _POLL_INTERVAL = 1.0  # seconds between DB polls

    def _event_generator():
        last_chunk = -1
        while True:
            # Expire all ORM objects so the next queries read fresh data from the DB.
            db.expire_all()

            current_job = db.query(Job).filter(Job.id == job_id).first()
            if current_job is None:
                yield 'event: error\ndata: {"detail": "job not found"}\n\n'
                return

            chunks = log_service.get_logs(
                db, job_id, stream_type=stream, after_chunk=last_chunk
            )
            for chunk in chunks:
                payload = JobLogRead.model_validate(chunk).model_dump_json()
                yield f"data: {payload}\n\n"
                last_chunk = chunk.chunk_index

            if current_job.status in _TERMINAL:
                yield "event: done\ndata: {}\n\n"
                return

            time.sleep(_POLL_INTERVAL)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/{public_id}/events",
    response_model=list[JobEventRead],
    summary="Get job events",
    responses={404: {"description": "Job not found"}},
)
def get_job_events(public_id: str, db: Session = Depends(get_db)) -> list[JobEventRead]:
    """Return the ordered lifecycle event log for a job."""
    job = _get_job_or_404(public_id, db)
    rows = (
        db.query(JobEvent)
        .filter(JobEvent.job_id == job.id)
        .order_by(JobEvent.created_at)
        .all()
    )
    return [JobEventRead.model_validate(r) for r in rows]
