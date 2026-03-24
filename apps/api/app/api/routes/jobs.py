"""Alignment job routes."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.jobs import Job, JobInput, JobLog, JobParam
from app.schemas.common import Page, PageMeta
from app.schemas.jobs import JobCreate, JobDetail, JobRead

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=Page[JobRead])
def list_jobs(
    job_type: str | None = None,
    status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[JobRead]:
    q = select(Job)
    if job_type:
        q = q.where(Job.job_type == job_type)
    if status:
        q = q.where(Job.status == status)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(Job.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page(
        items=[JobRead.model_validate(j) for j in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: str, db: Session = Depends(get_db)) -> JobDetail:
    job = db.scalar(
        select(Job)
        .where(Job.id == job_id)
        .options(
            selectinload(Job.params),
            selectinload(Job.logs),
            selectinload(Job.outputs),
        )
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobDetail.model_validate(job)


@router.post("", response_model=JobRead, status_code=201)
def create_job(payload: JobCreate, db: Session = Depends(get_db)) -> JobRead:
    job = Job(job_type=payload.job_type, status="pending")
    db.add(job)
    db.flush()

    db.add(JobInput(
        job_id=job.id, label="sequence_a", content_type="fasta",
        inline_content=payload.sequence_a,
    ))
    db.add(JobInput(
        job_id=job.id, label="sequence_b", content_type="fasta",
        inline_content=payload.sequence_b,
    ))

    for key, value in payload.params.items():
        db.add(JobParam(job_id=job.id, key=key, value=value))

    db.add(JobLog(job_id=job.id, sequence=0, level="INFO", message="Job created"))
    db.commit()
    db.refresh(job)
    return JobRead.model_validate(job)
