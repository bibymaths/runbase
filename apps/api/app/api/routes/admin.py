"""Admin routes — monitoring, ops, and application settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.job import Job
from app.models.settings import AppSetting
from app.repositories.settings_repo import SettingsRepository
from app.schemas.common import SuccessResponse
from app.schemas.settings import AppSettingRead, AppSettingUpsert

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/health",
    summary="Admin health check",
)
def admin_health() -> dict:
    """Return a simple liveness indicator for the API service."""
    return {"status": "ok", "service": "algocell-api"}


@router.get(
    "/queue-depth",
    summary="Job queue depth",
    description="Return current counts of pending, queued, and running jobs.",
)
def queue_depth(db: Session = Depends(get_db)) -> dict:
    """Return the current depth of each active job queue bucket."""
    pending = db.query(func.count(Job.id)).filter(Job.status == "pending").scalar() or 0
    queued = db.query(func.count(Job.id)).filter(Job.status == "queued").scalar() or 0
    running = db.query(func.count(Job.id)).filter(Job.status == "running").scalar() or 0
    return {"pending": pending, "queued": queued, "running": running}


@router.get(
    "/failed-jobs",
    summary="Failed job count",
)
def failed_jobs(db: Session = Depends(get_db)) -> dict:
    """Return the total number of jobs currently in the ``failed`` state."""
    count = db.query(func.count(Job.id)).filter(Job.status == "failed").scalar() or 0
    return {"failed_count": count}


@router.get(
    "/stats",
    summary="Aggregated job statistics",
    description="Return job counts grouped by status for dashboard use.",
)
def stats(db: Session = Depends(get_db)) -> dict:
    """Return total and per-status job counts."""
    rows = (
        db.query(Job.status, func.count(Job.id).label("count"))
        .group_by(Job.status)
        .all()
    )
    by_status = {row.status: row.count for row in rows}
    total = sum(by_status.values())
    return {"total": total, "by_status": by_status}


@router.post(
    "/requeue-failed",
    response_model=SuccessResponse,
    summary="Requeue failed jobs",
    description=(
        "Reset jobs stuck in ``failed`` back to ``pending`` so the scheduler will retry them."
    ),
)
def requeue_failed(db: Session = Depends(get_db)) -> SuccessResponse:
    """Bulk-requeue all failed jobs by resetting their status to ``pending``."""
    updated = (
        db.query(Job)
        .filter(Job.status == "failed")
        .all()
    )
    count = 0
    for job in updated:
        job.status = "pending"
        job.failure_reason = None
        count += 1
    db.commit()
    return SuccessResponse(message=f"Requeued {count} failed job(s).")


# ── Application settings ────────────────────────────────────────────────────


@router.get(
    "/settings",
    response_model=list[AppSettingRead],
    summary="List application settings",
)
def list_settings(db: Session = Depends(get_db)) -> list[AppSettingRead]:
    """Return all application settings ordered by key."""
    repo = SettingsRepository(db)
    return [AppSettingRead.model_validate(s) for s in repo.list_settings()]


@router.get(
    "/settings/{key:path}",
    response_model=AppSettingRead,
    summary="Get a single application setting",
    responses={404: {"description": "Setting not found"}},
)
def get_setting(
    key: str = Path(..., description="Dot-namespaced setting key, e.g. 'scheduler.max_workers'."),
    db: Session = Depends(get_db),
) -> AppSettingRead:
    """Fetch a single application setting by its key."""
    repo = SettingsRepository(db)
    setting = repo.get_setting(key)
    if setting is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found.")
    return AppSettingRead.model_validate(setting)


@router.put(
    "/settings/{key:path}",
    response_model=AppSettingRead,
    summary="Upsert an application setting",
)
def upsert_setting(
    key: str = Path(..., description="Dot-namespaced setting key."),
    body: AppSettingUpsert = ...,
    db: Session = Depends(get_db),
) -> AppSettingRead:
    """Create or update an application setting by its key."""
    repo = SettingsRepository(db)
    setting = repo.upsert_setting(key, body.value_json)
    db.commit()
    db.refresh(setting)
    return AppSettingRead.model_validate(setting)


@router.delete(
    "/settings/{key:path}",
    response_model=SuccessResponse,
    summary="Delete an application setting",
    responses={404: {"description": "Setting not found"}},
)
def delete_setting(
    key: str = Path(..., description="Dot-namespaced setting key."),
    db: Session = Depends(get_db),
) -> SuccessResponse:
    """Remove an application setting by its key."""
    setting = db.query(AppSetting).filter(AppSetting.key == key).first()
    if setting is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found.")
    db.delete(setting)
    db.commit()
    return SuccessResponse(message=f"Setting '{key}' deleted.")
