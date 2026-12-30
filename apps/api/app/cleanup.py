"""Delete what the retention settings say is due, dry-run by default (#29).

    cd apps/api
    uv run python -m app.cleanup            # show what would be deleted
    uv run python -m app.cleanup --apply    # delete it

RETENTION_WORKDIR_DAYS: a finished job's working folder is deleted that many
days after it finished. RETENTION_ARTIFACT_DAYS: likewise its artifacts, the
stored files and their records. 0 (the default) keeps them for ever. Jobs that
have not finished are never touched. Each deletion is recorded as a
``retention.cleanup`` event on the job.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.artifact import Artifact
from app.models.job import Job, JobEvent
from app.storage import get_storage

FINISHED = ("succeeded", "failed", "cancelled", "timed_out")


@dataclass
class Report:
    workdirs: list[Path] = field(default_factory=list)
    artifacts: list[Artifact] = field(default_factory=list)


def _ended_before(days: int):
    cutoff = datetime.now(UTC) - timedelta(days=days)
    return Job.status.in_(FINISHED), or_(Job.finished_at < cutoff, Job.cancelled_at < cutoff)


def cleanup(db: Session, apply: bool = False) -> Report:
    """What is due under the retention settings; deleted when ``apply``."""
    report = Report()
    root = Path(settings.artifact_storage_root).resolve()
    if settings.retention_workdir_days:
        for job in db.query(Job).filter(*_ended_before(settings.retention_workdir_days)):
            path = Path(job.working_directory) if job.working_directory else None
            # Only folders inside the storage root: never anything else on disk.
            if path and path.is_dir() and root in path.resolve().parents:
                report.workdirs.append(path)
                if apply:
                    shutil.rmtree(path)
                    _event(db, job, f"Deleted the working folder {path}.")
    if settings.retention_artifact_days:
        jobs = db.query(Job.id).filter(*_ended_before(settings.retention_artifact_days))
        for art in db.query(Artifact).filter(Artifact.job_id.in_(jobs.scalar_subquery())):
            report.artifacts.append(art)
            if apply:
                if art.storage_key:
                    get_storage().delete(art.storage_key)
                job = db.get(Job, art.job_id)
                db.delete(art)
                _event(db, job, f"Deleted the artifact {art.file_name} ({art.id}).")
    if apply:
        db.commit()
    return report


def _event(db: Session, job: Job, message: str) -> None:
    db.add(JobEvent(job_id=job.id, level="info", event_type="retention.cleanup", message=message))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="Delete (default: only show)")
    args = parser.parse_args(argv)
    if not (settings.retention_workdir_days or settings.retention_artifact_days):
        print("Retention is off (RETENTION_WORKDIR_DAYS and RETENTION_ARTIFACT_DAYS are 0).")
        return 0
    db = SessionLocal()
    try:
        report = cleanup(db, apply=args.apply)
    finally:
        db.close()
    verb = "deleted" if args.apply else "would delete"
    for path in report.workdirs:
        print(f"{verb}: working folder {path}")
    for art in report.artifacts:
        print(f"{verb}: artifact {art.storage_key}")
    if not report.workdirs and not report.artifacts:
        print("Nothing is due.")
    elif not args.apply:
        print("Dry run: run again with --apply to delete.")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
