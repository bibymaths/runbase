"""Log management service — append and query job log chunks."""

from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.job import Job, JobLog


def append_log(
    db: Session,
    job_id: str,
    stream_type: str,
    content: str,
) -> JobLog:
    """Append a log chunk to a job's log stream.

    Automatically assigns the next ``chunk_index`` for the given
    job + stream_type combination.
    """
    max_index = (
        db.query(func.max(JobLog.chunk_index))
        .filter(JobLog.job_id == job_id, JobLog.stream_type == stream_type)
        .scalar()
    )
    next_index = (max_index + 1) if max_index is not None else 0

    log_entry = JobLog(
        job_id=job_id,
        stream_type=stream_type,
        chunk_index=next_index,
        content=content,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)
    return log_entry


def get_logs(
    db: Session,
    job_id: str,
    stream_type: str | None = None,
    after_chunk: int | None = None,
) -> list[JobLog]:
    """Retrieve log chunks for a job, with optional filtering.

    Parameters
    ----------
    stream_type:
        Filter to a specific stream (``stdout`` or ``stderr``).
    after_chunk:
        Only return chunks with ``chunk_index`` greater than this value
        (useful for incremental polling).
    """
    q = db.query(JobLog).filter(JobLog.job_id == job_id)

    if stream_type is not None:
        q = q.filter(JobLog.stream_type == stream_type)

    if after_chunk is not None:
        q = q.filter(JobLog.chunk_index > after_chunk)

    return q.order_by(JobLog.chunk_index).all()


def get_seashells_url(job: Job) -> str | None:
    """Return the seashells live-streaming URL for a job, if set."""
    return job.seashells_session_url
