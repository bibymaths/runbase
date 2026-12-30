"""Sweep routes: one tool over a grid of inputs as a group of jobs (#56)."""

from __future__ import annotations

import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import Principal, require_user
from app.db.session import get_db
from app.models.job import Job
from app.models.sweep import Sweep
from app.models.tool import Tool
from app.schemas.common import Page, PageMeta
from app.schemas.job import JobSummary
from app.schemas.sweep import SweepCreate, SweepDetail, SweepRead
from app.services import audit_service, sweep_service

router = APIRouter(prefix="/sweeps", tags=["sweeps"], dependencies=[Depends(require_user)])


def _read(db: Session, sweep: Sweep) -> dict:
    counts = sweep_service.counts(db, sweep)
    tool = db.get(Tool, sweep.tool_id)
    return {
        "id": sweep.id,
        "public_id": sweep.public_id,
        "name": sweep.name,
        "tool_slug": tool.slug if tool else "",
        "user_id": sweep.user_id,
        "created_at": sweep.created_at,
        "total": sum(counts.values()),
        "counts": counts,
    }


def _check_owner(sweep: Sweep, user: Principal) -> None:
    if not user.is_admin and sweep.user_id != user.id:
        raise HTTPException(status_code=403, detail="This is another user's sweep.")


@router.post("", response_model=SweepRead, status_code=201, summary="Submit a sweep")
def create_sweep(
    body: SweepCreate, db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> SweepRead:
    """Create one job per grid combination (or input set); all are checked first."""
    sweep = sweep_service.create(db, body, user.id)
    read = _read(db, sweep)
    audit_service.record(
        db,
        user,
        "sweep.submit",
        "sweep",
        sweep.public_id,
        {"tool": body.tool_slug, "jobs": read["total"]},
    )
    return SweepRead(**read)


@router.get("", response_model=Page[SweepRead], summary="List sweeps")
def list_sweeps(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> Page[SweepRead]:
    query = db.query(Sweep)
    total = query.count()
    rows = (
        query.order_by(Sweep.created_at.desc(), Sweep.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return Page[SweepRead](
        items=[SweepRead(**_read(db, s)) for s in rows],
        meta=PageMeta(
            page=page,
            per_page=per_page,
            total=total,
            total_pages=max(1, math.ceil(total / per_page)),
        ),
    )


@router.get("/{public_id}", response_model=SweepDetail, summary="A sweep and its jobs")
def get_sweep(public_id: str, db: Session = Depends(get_db)) -> SweepDetail:
    sweep = sweep_service.get(db, public_id)
    jobs = db.query(Job).filter(Job.sweep_id == sweep.id).order_by(Job.created_at).all()
    return SweepDetail(
        **_read(db, sweep),
        spec_json=sweep.spec_json,
        jobs=[JobSummary.model_validate(j) for j in jobs],
    )


@router.post("/{public_id}/cancel", summary="Cancel a sweep's waiting and running jobs")
def cancel_sweep(
    public_id: str, db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> dict:
    sweep = sweep_service.get(db, public_id)
    _check_owner(sweep, user)
    n = sweep_service.cancel(db, sweep)
    audit_service.record(db, user, "sweep.cancel", "sweep", public_id, {"cancelled": n})
    return {"cancelled": n}


@router.post("/{public_id}/retry", summary="Retry a sweep's failed, cancelled and timed-out jobs")
def retry_sweep(
    public_id: str, db: Session = Depends(get_db), user: Principal = Depends(require_user)
) -> dict:
    sweep = sweep_service.get(db, public_id)
    _check_owner(sweep, user)
    n = sweep_service.retry(db, sweep)
    audit_service.record(db, user, "sweep.retry", "sweep", public_id, {"retried": n})
    return {"retried": n}
