"""Admin routes — stubs for monitoring / ops endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.job import Job

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/health")
def admin_health() -> dict:
    return {"status": "ok", "service": "algocell-api"}


@router.get("/queue-depth")
def queue_depth(db: Session = Depends(get_db)) -> dict:
    pending = db.query(func.count(Job.id)).filter(Job.status == "pending").scalar() or 0
    queued = db.query(func.count(Job.id)).filter(Job.status == "queued").scalar() or 0
    running = db.query(func.count(Job.id)).filter(Job.status == "running").scalar() or 0
    return {"pending": pending, "queued": queued, "running": running}


@router.get("/failed-jobs")
def failed_jobs(db: Session = Depends(get_db)) -> dict:
    count = db.query(func.count(Job.id)).filter(Job.status == "failed").scalar() or 0
    return {"failed_count": count}
