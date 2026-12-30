"""Admin routes — monitoring, ops, and application settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import auth
from app.api.deps import Principal, require_admin
from app.core.config import settings
from app.db.session import get_db
from app.models.job import Job
from app.models.settings import AppSetting
from app.models.user import User
from app.repositories.settings_repo import SettingsRepository
from app.schemas.common import SuccessResponse
from app.schemas.settings import AppSettingRead, AppSettingUpsert
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services import audit_service

# Every admin route needs the admin role.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get(
    "/health",
    summary="Admin health check",
)
def admin_health() -> dict:
    """Return a simple liveness indicator for the API service."""
    return {"status": "ok", "service": "runbase-api"}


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
    rows = db.query(Job.status, func.count(Job.id).label("count")).group_by(Job.status).all()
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
def requeue_failed(
    db: Session = Depends(get_db), user: Principal = Depends(require_admin)
) -> SuccessResponse:
    """Bulk-requeue all failed jobs by resetting their status to ``pending``."""
    count = (
        db.query(Job)
        .filter(Job.status == "failed")
        .update({"status": "pending", "failure_reason": None}, synchronize_session=False)
    )
    db.commit()
    audit_service.record(db, user, "jobs.requeue_failed", detail={"count": count})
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
    user: Principal = Depends(require_admin),
) -> AppSettingRead:
    """Create or update an application setting by its key."""
    repo = SettingsRepository(db)
    setting = repo.upsert_setting(key, body.value_json)
    db.commit()
    audit_service.record(db, user, "setting.upsert", "setting", key)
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
    user: Principal = Depends(require_admin),
) -> SuccessResponse:
    """Remove an application setting by its key."""
    setting = db.query(AppSetting).filter(AppSetting.key == key).first()
    if setting is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=f"Setting '{key}' not found.")
    db.delete(setting)
    db.commit()
    audit_service.record(db, user, "setting.delete", "setting", key)
    return SuccessResponse(message=f"Setting '{key}' deleted.")


# ── Users (AUTH_MODE=jwt) ───────────────────────────────────────────────────


def _jwt_mode_only() -> None:
    if settings.auth_mode != "jwt":
        raise HTTPException(
            status_code=409, detail=f"AUTH_MODE={settings.auth_mode} has no user accounts."
        )


@router.get("/users", response_model=list[UserRead], summary="List users")
def list_users(db: Session = Depends(get_db)) -> list[UserRead]:
    _jwt_mode_only()
    return [UserRead.model_validate(u) for u in db.query(User).order_by(User.email).all()]


@router.post(
    "/users",
    response_model=UserRead,
    status_code=201,
    summary="Create a user",
    responses={409: {"description": "Email already registered"}},
)
def create_user(
    body: UserCreate, db: Session = Depends(get_db), user: Principal = Depends(require_admin)
) -> UserRead:
    _jwt_mode_only()
    if auth.get_user_by_email(db, body.email) is not None:
        raise HTTPException(status_code=409, detail=f"{body.email} is already registered.")
    created = auth.create_user(db, body.email, body.password, body.role, body.display_name)
    db.commit()
    audit_service.record(db, user, "user.create", "user", created.id, {"role": body.role})
    return UserRead.model_validate(created)


@router.patch(
    "/users/{user_id}",
    response_model=UserRead,
    summary="Change a user's name, role, password or access",
    responses={404: {"description": "User not found"}},
)
def update_user(
    user_id: str,
    body: UserUpdate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_admin),
) -> UserRead:
    _jwt_mode_only()
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found.")
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    password = changes.pop("password", None)
    for field, value in changes.items():
        setattr(target, field, value)
    if password is not None:
        target.hashed_password = auth.hash_password(password)
    db.commit()
    fields = sorted(changes) + (["password"] if password is not None else [])
    audit_service.record(db, user, "user.update", "user", user_id, {"fields": fields})
    db.refresh(target)
    return UserRead.model_validate(target)
