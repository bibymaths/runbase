"""Job lifecycle service — submit, cancel, retry, status transitions."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, DomainValidationError, NotFoundError
from app.models.job import Job, JobDependency, JobEvent, JobInput, JobResult
from app.models.tool import Tool
from app.services.validation import validate_inputs

# Valid status transitions: source -> set of allowed targets
_VALID_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"queued", "cancelled"},
    "queued": {"running", "cancelled"},
    "running": {"succeeded", "failed", "cancelled", "timed_out"},
}

# Map of status -> timestamp field to set on transition
_TIMESTAMP_FIELDS: dict[str, str] = {
    "queued": "queued_at",
    "running": "started_at",
    "succeeded": "finished_at",
    "failed": "finished_at",
    "cancelled": "cancelled_at",
    "timed_out": "finished_at",
}


def _generate_public_id() -> str:
    """Generate an 8-character random hex public identifier."""
    return uuid4().hex[:8]


def _now() -> datetime:
    return datetime.now(UTC)


def new_job(
    db: Session,
    tool: Tool,
    input_json: dict | None,
    *,
    user_id: str | None = None,
    submit_source: str = "api",
    timeout_seconds: int | None = None,
    tool_version_id: str | None = None,
    sweep_id: str | None = None,
    depends_on: list[tuple[Job, str]] | None = None,
    message: str = "Job submitted via API.",
) -> Job:
    """Add a job, its inputs, its dependencies and its first event; no commit."""
    job = Job(
        public_id=_generate_public_id(),
        tool_id=tool.id,
        tool_version_id=tool_version_id,
        user_id=user_id,
        submit_source=submit_source,
        timeout_seconds=timeout_seconds,
        sweep_id=sweep_id,
    )
    db.add(job)
    db.flush()
    db.add(JobInput(job_id=job.id, input_json=input_json))
    for dep, alias in depends_on or []:
        db.add(JobDependency(job_id=job.id, depends_on_id=dep.id, alias=alias))
    db.add(JobEvent(job_id=job.id, level="info", event_type="job.submitted", message=message))
    return job


def check_timeout(timeout_seconds: int | None) -> None:
    if timeout_seconds is not None and timeout_seconds > settings.max_job_timeout:
        raise DomainValidationError(
            f"timeout_seconds {timeout_seconds} is above MAX_JOB_TIMEOUT "
            f"({settings.max_job_timeout} s)."
        )


def active_tool(db: Session, tool_slug: str) -> Tool:
    tool = db.query(Tool).filter(Tool.slug == tool_slug).first()
    if not tool:
        raise NotFoundError(f"Tool '{tool_slug}' not found.")
    if not tool.is_active:
        raise DomainValidationError(f"Tool '{tool_slug}' is not active.")
    return tool


def resolve_jobs(db: Session, public_ids: list[str]) -> list[Job]:
    """The jobs named by public id, in order; 404 for one that does not exist."""
    jobs = []
    for public_id in public_ids:
        job = get_job_detail(db, public_id)
        if job is None:
            raise NotFoundError(f"Job '{public_id}' not found.")
        jobs.append(job)
    return jobs


def submit_job(
    db: Session,
    tool_slug: str,
    input_json: dict | None = None,
    user_id: str | None = None,
    submit_source: str = "api",
    timeout_seconds: int | None = None,
    tool_version_id: str | None = None,
    depends_on: list[str] | None = None,
) -> Job:
    """Create a new job for the given tool.

    Validates the tool exists and is active and the inputs match its schema,
    and creates the Job row, its JobInput, its dependencies (public ids of the
    jobs it waits for) and an initial ``job.submitted`` event.
    """
    check_timeout(timeout_seconds)
    tool = active_tool(db, tool_slug)
    validate_inputs(tool.input_schema_json, input_json)
    deps = resolve_jobs(db, depends_on or [])
    job = new_job(
        db,
        tool,
        input_json,
        user_id=user_id,
        submit_source=submit_source,
        timeout_seconds=timeout_seconds,
        tool_version_id=tool_version_id,
        depends_on=[(d, d.public_id) for d in deps],
    )
    db.commit()
    db.refresh(job)
    return job


def cancel_job(db: Session, public_id: str, reason: str | None = None) -> Job:
    """Cancel a job that is still pending, queued, or running."""
    job = get_job_detail(db, public_id)
    if job is None:
        raise NotFoundError("Job not found.")

    cancellable = {"pending", "queued", "running"}
    if job.status not in cancellable:
        raise ConflictError(f"Cannot cancel job in '{job.status}' state.")

    job.status = "cancelled"
    job.cancelled_at = _now()
    if reason:
        job.failure_reason = reason  # shown with the job, e.g. a failed dependency

    event = JobEvent(
        job_id=job.id,
        level="warn",
        event_type="job.cancelled",
        message=reason or "Job cancelled by user.",
    )
    db.add(event)
    db.commit()
    db.refresh(job)
    return job


def retry_job(db: Session, public_id: str) -> Job:
    """Create a new job from the same inputs as the original."""
    original = get_job_detail(db, public_id)
    if original is None:
        raise NotFoundError("Job not found.")

    retryable = {"failed", "cancelled", "timed_out"}
    if original.status not in retryable:
        raise ConflictError("Only failed/cancelled/timed_out jobs can be retried.")
    # The tool's schema may have changed since: check against the current one.
    tool = db.get(Tool, original.tool_id)
    for inp in original.inputs:
        validate_inputs(tool.input_schema_json if tool else None, inp.input_json)

    new_job = Job(
        public_id=_generate_public_id(),
        tool_id=original.tool_id,
        tool_version_id=original.tool_version_id,
        user_id=original.user_id,
        submit_source="retry",
        # A retry stays in its original's sweep (#56).
        sweep_id=original.sweep_id,
    )
    db.add(new_job)
    db.flush()

    for inp in original.inputs:
        db.add(
            JobInput(
                job_id=new_job.id,
                input_json=inp.input_json,
                normalized_cli_args_json=inp.normalized_cli_args_json,
            )
        )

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
    return new_job


def record_result(
    db: Session,
    job_id: str,
    success: bool,
    summary: dict | None = None,
    metrics: dict | None = None,
    result_data: dict | None = None,
) -> JobResult:
    """Create (or update) a :class:`JobResult` record for a job.

    Raises :class:`~app.core.errors.NotFoundError` if the job does not exist,
    keeping the service API consistent with all other entry points.
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise NotFoundError("Job not found.")

    result = db.query(JobResult).filter(JobResult.job_id == job_id).first()
    if result is not None:
        result.completed_successfully = success
        result.summary_json = summary
        result.metrics_json = metrics
        result.result_json = result_data
    else:
        result = JobResult(
            job_id=job_id,
            completed_successfully=success,
            summary_json=summary,
            metrics_json=metrics,
            result_json=result_data,
        )
        db.add(result)
    db.commit()
    db.refresh(result)
    return result


def get_job_detail(db: Session, public_id: str) -> Job | None:
    """Fetch a job by its public_id, or return None."""
    return db.query(Job).filter(Job.public_id == public_id).first()


def transition_status(
    db: Session,
    job_id: str,
    new_status: str,
    *,
    exit_code: int | None = None,
    failure_reason: str | None = None,
    runner_host: str | None = None,
    working_directory: str | None = None,
) -> Job:
    """Move a job to a new status, enforcing valid transitions.

    Updates the appropriate timestamp column and creates a JobEvent.
    """
    job = db.query(Job).filter(Job.id == job_id).first()
    if job is None:
        raise NotFoundError("Job not found.")

    # Idempotent: if already in the target status, return as-is.
    if job.status == new_status:
        event = JobEvent(
            job_id=job.id,
            level="info",
            event_type=f"job.{new_status}.idempotent",
            message=f"Idempotent no-op: job already in '{new_status}'.",
        )
        db.add(event)
        db.commit()
        db.refresh(job)
        return job

    allowed = _VALID_TRANSITIONS.get(job.status, set())
    if new_status not in allowed:
        raise DomainValidationError(f"Invalid transition: '{job.status}' -> '{new_status}'.")

    job.status = new_status

    # Set the timestamp for the new status
    ts_field = _TIMESTAMP_FIELDS.get(new_status)
    if ts_field:
        setattr(job, ts_field, _now())

    # Optional metadata
    if exit_code is not None:
        job.exit_code = exit_code
    if failure_reason is not None:
        job.failure_reason = failure_reason
    if runner_host is not None:
        job.runner_host = runner_host
    if working_directory is not None:
        job.working_directory = working_directory

    event = JobEvent(
        job_id=job.id,
        level="info" if new_status in ("queued", "running", "succeeded") else "error",
        event_type=f"job.{new_status}",
        message=f"Job transitioned to '{new_status}'.",
    )
    db.add(event)
    db.commit()
    db.refresh(job)
    return job
