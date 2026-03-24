"""Pydantic schemas for studies and datasets."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class StudyRead(BaseModel):
    id: str
    name: str
    description: str | None
    organism: str | None
    modality: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetRead(BaseModel):
    id: str
    study_id: str
    name: str
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class SampleRead(BaseModel):
    id: str
    dataset_id: str
    name: str
    condition: str | None
    disease: str | None
    organism: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
