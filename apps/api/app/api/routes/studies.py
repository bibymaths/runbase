"""Studies, datasets, and samples routes."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.core import Dataset, Sample, Study
from app.schemas.common import Page, PageMeta
from app.schemas.studies import DatasetRead, SampleRead, StudyRead

router = APIRouter(prefix="/studies", tags=["studies"])


_STUDY_SORT_COLS = {
    "name": Study.name,
    "modality": Study.modality,
    "organism": Study.organism,
    "created_at": Study.created_at,
}


@router.get("", response_model=Page[StudyRead])
def list_studies(
    modality: str | None = None,
    organism: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    sort: str = Query("created_at"),
    dir: Literal["asc", "desc"] = Query("desc"),
    db: Session = Depends(get_db),
) -> Page[StudyRead]:
    q = select(Study)
    if modality:
        q = q.where(Study.modality == modality)
    if organism:
        q = q.where(Study.organism.ilike(f"%{organism}%"))
    sort_col = _STUDY_SORT_COLS.get(sort, Study.created_at)
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
    items = db.scalars(
        q.order_by(sort_col.desc() if dir == "desc" else sort_col.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(
        items=[StudyRead.model_validate(s) for s in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/datasets", response_model=Page[DatasetRead])
def list_datasets(
    study_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[DatasetRead]:
    q = select(Dataset)
    if study_id:
        q = q.where(Dataset.study_id == study_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return Page(
        items=[DatasetRead.model_validate(d) for d in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/samples", response_model=Page[SampleRead])
def list_samples(
    dataset_id: str | None = None,
    condition: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[SampleRead]:
    q = select(Sample)
    if dataset_id:
        q = q.where(Sample.dataset_id == dataset_id)
    if condition:
        q = q.where(Sample.condition.ilike(f"%{condition}%"))
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return Page(
        items=[SampleRead.model_validate(s) for s in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/{study_id}", response_model=StudyRead)
def get_study(study_id: str, db: Session = Depends(get_db)) -> StudyRead:
    study = db.scalar(select(Study).where(Study.id == study_id))
    if study is None:
        raise HTTPException(status_code=404, detail="Study not found")
    return StudyRead.model_validate(study)
