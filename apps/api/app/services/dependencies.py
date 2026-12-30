"""Job dependencies: which jobs may run, which must be cancelled, and the
outputs a job gets from the jobs it waited for (#57)."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Query, Session, aliased

from app.models.artifact import Artifact
from app.models.job import Job, JobDependency
from app.storage import get_storage

logger = logging.getLogger(__name__)

FAILED = ("failed", "cancelled", "timed_out")
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def runnable_pending(db: Session) -> Query:
    """Pending jobs whose dependencies have all succeeded (or that have none)."""
    dep = aliased(Job)
    waiting = (
        select(JobDependency.job_id)
        .join(dep, dep.id == JobDependency.depends_on_id)
        .where(dep.status != "succeeded")
    )
    return db.query(Job).filter(Job.status == "pending", Job.id.not_in(waiting))


def cancel_blocked(db: Session) -> int:
    """Cancel pending jobs whose dependency failed, was cancelled or timed out,
    and the jobs after them. Returns how many."""
    from app.services import job_service

    cancelled = 0
    while True:
        dep = aliased(Job)
        rows = (
            db.query(Job, dep)
            .join(JobDependency, JobDependency.job_id == Job.id)
            .join(dep, dep.id == JobDependency.depends_on_id)
            .filter(Job.status == "pending", dep.status.in_(FAILED))
            .all()
        )
        if not rows:
            return cancelled
        seen = set()
        for job, failed in rows:
            if job.id in seen:
                continue
            seen.add(job.id)
            job_service.cancel_job(
                db,
                job.public_id,
                reason=f"Dependency {failed.public_id} ended as {failed.status}.",
            )
            cancelled += 1


def stage_inputs(db: Session, job: Job, workdir: Path) -> list[Path]:
    """Copy each dependency's artifacts into <workdir>/inputs/<alias>/."""
    staged = []
    links = db.query(JobDependency).filter(JobDependency.job_id == job.id).all()
    storage = get_storage()
    for link in links:
        folder = workdir / "inputs" / (_SAFE.sub("_", link.alias) or link.depends_on_id)
        for art in db.query(Artifact).filter(Artifact.job_id == link.depends_on_id):
            if not art.storage_key or not art.file_name:
                continue
            target = folder / Path(art.file_name).name
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                with storage.open(art.storage_key) as src, open(target, "wb") as out:
                    while chunk := src.read(1 << 16):
                        out.write(chunk)
            except FileNotFoundError:
                logger.warning(
                    "Artifact %s of job %s is gone from the storage.", art.id, link.depends_on_id
                )
                continue
            staged.append(target)
    return staged
