"""Pydantic schemas for proteins and PTM."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ProteinRead(BaseModel):
    id: str
    uniprot_id: str | None
    gene_name: str | None
    name: str
    organism: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class PtmSiteRead(BaseModel):
    id: str
    protein_id: str
    residue: str
    position: int
    modification: str
    description: str | None

    model_config = {"from_attributes": True}


class PtmMeasurementRead(BaseModel):
    id: str
    ptm_site_id: str
    assay_id: str
    timepoint_id: str | None
    condition: str | None
    value: float | None
    log2_ratio: float | None
    p_value: float | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ProteinDetail(ProteinRead):
    ptm_sites: list[PtmSiteRead] = []
