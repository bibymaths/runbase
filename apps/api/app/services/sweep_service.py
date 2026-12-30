"""Sweeps: create a group of jobs over a grid of inputs, and act on the group (#56)."""

from __future__ import annotations

import itertools
import secrets
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import DomainValidationError, NotFoundError
from app.models.job import Job, JobEvent, JobInput
from app.models.sweep import Sweep
from app.models.tool import Tool
from app.schemas.sweep import SweepCreate
from app.services import job_service
from app.services.validation import validate_inputs

RETRYABLE = ("failed", "cancelled", "timed_out")
CANCELLABLE = ("pending", "queued", "running")


def input_sets(data: SweepCreate) -> list[dict[str, Any]]:
    """Every job's inputs: the fixed inputs plus a grid combination or an input set."""
    if data.grid is not None:
        names = list(data.grid)
        combos = itertools.product(*(data.grid[n] for n in names))
        return [{**data.inputs, **dict(zip(names, combo, strict=True))} for combo in combos]
    return [{**data.inputs, **s} for s in data.input_sets or []]


def _size(data: SweepCreate) -> int:
    if data.grid is not None:
        size = 1
        for values in data.grid.values():
            size *= len(values)
        return size
    return len(data.input_sets or [])


def create(db: Session, data: SweepCreate, user_id: str | None) -> Sweep:
    """All the sweep's jobs, or none: every input set is checked first."""
    size = _size(data)
    if size > settings.max_sweep_size:
        raise DomainValidationError(
            f"The sweep makes {size} jobs; MAX_SWEEP_SIZE is {settings.max_sweep_size}."
        )
    tool = db.query(Tool).filter(Tool.slug == data.tool_slug).first()
    if tool is None:
        raise NotFoundError(f"Tool '{data.tool_slug}' not found.")
    if not tool.is_active:
        raise DomainValidationError(f"Tool '{data.tool_slug}' is not active.")
    if data.timeout_seconds and data.timeout_seconds > settings.max_job_timeout:
        raise DomainValidationError(
            f"timeout_seconds is above MAX_JOB_TIMEOUT ({settings.max_job_timeout} s)."
        )
    sets = input_sets(data)
    errors = []
    for i, inputs in enumerate(sets):
        try:
            validate_inputs(tool.input_schema_json, inputs)
        except DomainValidationError as exc:
            prefix = "input_sets" if data.input_sets is not None else "grid"
            for e in exc.errors or []:
                path = f"{prefix}.{i}" + (f".{e['path']}" if e["path"] else "")
                errors.append({"path": path, "message": e["message"]})
    if errors:
        raise DomainValidationError(
            f"{len(errors)} problem(s) in the sweep's inputs; no job was created.", errors=errors
        )

    sweep = Sweep(
        public_id=secrets.token_hex(4),
        name=data.name,
        tool_id=tool.id,
        user_id=user_id,
        spec_json=data.model_dump(include={"inputs", "grid", "input_sets"}, exclude_none=True),
    )
    db.add(sweep)
    db.flush()
    for inputs in sets:
        job = Job(
            public_id=job_service._generate_public_id(),
            tool_id=tool.id,
            user_id=user_id,
            submit_source="sweep",
            timeout_seconds=data.timeout_seconds,
            sweep_id=sweep.id,
        )
        db.add(job)
        db.flush()
        db.add(JobInput(job_id=job.id, input_json=inputs))
        db.add(
            JobEvent(
                job_id=job.id,
                level="info",
                event_type="job.submitted",
                message=f"Job submitted in sweep {sweep.public_id}.",
            )
        )
    db.commit()
    db.refresh(sweep)
    return sweep


def get(db: Session, public_id: str) -> Sweep:
    sweep = db.query(Sweep).filter(Sweep.public_id == public_id).first()
    if sweep is None:
        raise NotFoundError("Sweep not found.")
    return sweep


def counts(db: Session, sweep: Sweep) -> dict[str, int]:
    rows = (
        db.query(Job.status, func.count())
        .filter(Job.sweep_id == sweep.id)
        .group_by(Job.status)
        .all()
    )
    return {status: n for status, n in rows}


def cancel(db: Session, sweep: Sweep) -> int:
    jobs = db.query(Job).filter(Job.sweep_id == sweep.id, Job.status.in_(CANCELLABLE)).all()
    for job in jobs:
        job_service.cancel_job(db, job.public_id, reason=f"Sweep {sweep.public_id} cancelled.")
    return len(jobs)


def retry(db: Session, sweep: Sweep) -> int:
    """Retry each failed, cancelled or timed-out job of the sweep once."""
    jobs = (
        db.query(Job)
        .filter(Job.sweep_id == sweep.id, Job.status.in_(RETRYABLE), Job.retry_count == 0)
        .all()
    )
    for job in jobs:
        job_service.retry_job(db, job.public_id)
    return len(jobs)
