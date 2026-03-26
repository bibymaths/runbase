"""Job repository — data-access layer for Job, JobInput, JobEvent, JobLog, JobResult."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func

from app.models.job import Job, JobEvent, JobInput, JobLog, JobResult

from .base import BaseRepository


class JobRepository(BaseRepository):
    # -- Job ---------------------------------------------------------------

    def get_by_id(self, job_id: str) -> Job | None:
        return self.db.query(Job).filter(Job.id == job_id).first()

    def get_by_public_id(self, public_id: str) -> Job | None:
        return self.db.query(Job).filter(Job.public_id == public_id).first()

    def count(self, *, status: str | None = None, tool_id: str | None = None) -> int:
        q = self.db.query(func.count(Job.id))
        if status:
            q = q.filter(Job.status == status)
        if tool_id:
            q = q.filter(Job.tool_id == tool_id)
        return q.scalar() or 0

    def list_page(
        self,
        *,
        page: int = 1,
        per_page: int = 20,
        status: str | None = None,
        tool_id: str | None = None,
        sort: str = "created_at",
        order: str = "desc",
    ) -> list[Job]:
        q = self.db.query(Job)
        if status:
            q = q.filter(Job.status == status)
        if tool_id:
            q = q.filter(Job.tool_id == tool_id)

        # Restrict sorting to known-safe column attributes to avoid calling
        # .asc()/.desc() on non-column attributes (relationships, properties).
        _allowed_sort: dict[str, Any] = {
            "id": Job.id,
            "status": Job.status,
            "tool_id": Job.tool_id,
            "created_at": Job.created_at,
        }
        sort_col = _allowed_sort.get(sort, Job.created_at)
        q = q.order_by(sort_col.asc() if order == "asc" else sort_col.desc())
        return q.offset((page - 1) * per_page).limit(per_page).all()

    def create(self, **kwargs: Any) -> Job:
        job = Job(**kwargs)
        self.db.add(job)
        self.db.flush()
        return job

    def save(self, job: Job) -> Job:
        return self._flush_and_refresh(job)

    # -- JobInput ----------------------------------------------------------

    def create_input(self, **kwargs: Any) -> JobInput:
        inp = JobInput(**kwargs)
        self.db.add(inp)
        return inp

    def list_inputs(self, job_id: str) -> list[JobInput]:
        return self.db.query(JobInput).filter(JobInput.job_id == job_id).all()

    # -- JobEvent ----------------------------------------------------------

    def create_event(self, **kwargs: Any) -> JobEvent:
        event = JobEvent(**kwargs)
        self.db.add(event)
        return event

    def list_events(self, job_id: str) -> list[JobEvent]:
        return (
            self.db.query(JobEvent)
            .filter(JobEvent.job_id == job_id)
            .order_by(JobEvent.created_at)
            .all()
        )

    # -- JobLog ------------------------------------------------------------

    def next_log_chunk_index(self, job_id: str, stream_type: str) -> int:
        max_index = (
            self.db.query(func.max(JobLog.chunk_index))
            .filter(JobLog.job_id == job_id, JobLog.stream_type == stream_type)
            .scalar()
        )
        return (max_index + 1) if max_index is not None else 0

    def create_log(self, **kwargs: Any) -> JobLog:
        log_entry = JobLog(**kwargs)
        self.db.add(log_entry)
        return self._flush_and_refresh(log_entry)

    def list_logs(
        self,
        job_id: str,
        *,
        stream_type: str | None = None,
        after_chunk: int | None = None,
    ) -> list[JobLog]:
        q = self.db.query(JobLog).filter(JobLog.job_id == job_id)
        if stream_type is not None:
            q = q.filter(JobLog.stream_type == stream_type)
        if after_chunk is not None:
            q = q.filter(JobLog.chunk_index > after_chunk)
        return q.order_by(JobLog.chunk_index).all()

    # -- JobResult ---------------------------------------------------------

    def get_result(self, job_id: str) -> JobResult | None:
        return self.db.query(JobResult).filter(JobResult.job_id == job_id).first()

    def create_result(self, **kwargs: Any) -> JobResult:
        result = JobResult(**kwargs)
        self.db.add(result)
        return self._flush_and_refresh(result)
