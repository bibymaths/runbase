"""Pipelines: named steps that wait for each other, created all or nothing (#57)."""

from __future__ import annotations

from collections import deque

from sqlalchemy.orm import Session

from app.core.errors import DomainValidationError
from app.models.job import Job
from app.schemas.job import PipelineCreate
from app.services import job_service
from app.services.validation import validate_inputs


def order(data: PipelineCreate) -> list[str]:
    """The steps in an order where each comes after the steps it waits for."""
    names = [s.name for s in data.steps]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise DomainValidationError(f"Step names must be unique: {', '.join(twice)} appear twice.")
    after = {s.name: list(dict.fromkeys(s.after)) for s in data.steps}
    for name, deps in after.items():
        unknown = [d for d in deps if d not in after]
        if unknown:
            raise DomainValidationError(
                f"Step {name} waits for unknown steps: {', '.join(unknown)}."
            )
    waiting = {name: len(deps) for name, deps in after.items()}
    ready = deque(n for n in names if waiting[n] == 0)
    result = []
    while ready:
        name = ready.popleft()
        result.append(name)
        for other, deps in after.items():
            if name in deps:
                waiting[other] -= 1
                if waiting[other] == 0:
                    ready.append(other)
    if len(result) != len(names):
        stuck = sorted(n for n in names if n not in result)
        raise DomainValidationError(f"The steps form a cycle: {', '.join(stuck)}.")
    return result


def create(db: Session, data: PipelineCreate, user_id: str | None) -> dict[str, Job]:
    """Every step's job, with its dependencies; nothing if one step is invalid."""
    steps = {s.name: s for s in data.steps}
    names = order(data)
    tools, errors = {}, []
    for name in names:
        step = steps[name]
        job_service.check_timeout(step.timeout_seconds)
        tools[name] = job_service.active_tool(db, step.tool_slug)
        try:
            validate_inputs(tools[name].input_schema_json, step.input_json)
        except DomainValidationError as exc:
            for e in exc.errors or []:
                path = f"steps.{name}" + (f".{e['path']}" if e["path"] else "")
                errors.append({"path": path, "message": e["message"]})
    if errors:
        raise DomainValidationError(
            f"{len(errors)} problem(s) in the steps' inputs; no job was created.", errors=errors
        )
    jobs: dict[str, Job] = {}
    for name in names:
        step = steps[name]
        jobs[name] = job_service.new_job(
            db,
            tools[name],
            step.input_json,
            user_id=user_id,
            submit_source="pipeline",
            timeout_seconds=step.timeout_seconds,
            depends_on=[(jobs[d], d) for d in dict.fromkeys(step.after)],
            message=f"Step {name} of a pipeline.",
        )
    db.commit()
    return jobs
