"""Features and measurements routes."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.core import Feature, Measurement
from app.schemas.common import Page, PageMeta

router = APIRouter(tags=["data"])


class FeatureRead(BaseModel):
    id: str
    feature_type: str
    name: str
    accession: str | None
    description: str | None

    model_config = {"from_attributes": True}


class MeasurementRead(BaseModel):
    id: str
    assay_id: str
    feature_id: str
    timepoint_id: str | None
    value: float | None
    unit: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("/features", response_model=Page[FeatureRead])
def list_features(
    feature_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[FeatureRead]:
    q = select(Feature)
    if feature_type:
        q = q.where(Feature.feature_type == feature_type)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return Page(
        items=[FeatureRead.model_validate(f) for f in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/measurements", response_model=Page[MeasurementRead])
def list_measurements(
    assay_id: str | None = None,
    feature_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> Page[MeasurementRead]:
    q = select(Measurement)
    if assay_id:
        q = q.where(Measurement.assay_id == assay_id)
    if feature_id:
        q = q.where(Measurement.feature_id == feature_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(q.offset((page - 1) * page_size).limit(page_size)).all()
    return Page(
        items=[MeasurementRead.model_validate(m) for m in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )
