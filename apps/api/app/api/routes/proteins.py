"""Proteins and PTM routes."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.models.ptm import Protein
from app.schemas.common import Page, PageMeta
from app.schemas.proteins import ProteinDetail, ProteinRead

router = APIRouter(prefix="/proteins", tags=["proteins"])


_PROTEIN_SORT_COLS = {
    "gene_name": Protein.gene_name,
    "name": Protein.name,
    "organism": Protein.organism,
    "uniprot_id": Protein.uniprot_id,
}


@router.get("", response_model=Page[ProteinRead])
def list_proteins(
    gene_name: str | None = None,
    organism: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=200),
    sort: str = Query("gene_name"),
    dir: Literal["asc", "desc"] = Query("asc"),
    db: Session = Depends(get_db),
) -> Page[ProteinRead]:
    q = select(Protein)
    if gene_name:
        q = q.where(Protein.gene_name.ilike(f"%{gene_name}%"))
    if organism:
        q = q.where(Protein.organism.ilike(f"%{organism}%"))
    sort_col = _PROTEIN_SORT_COLS.get(sort, Protein.gene_name)
    total = db.scalar(select(func.count()).select_from(q.order_by(None).subquery())) or 0
    items = db.scalars(
        q.order_by(sort_col.desc() if dir == "desc" else sort_col.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return Page(
        items=[ProteinRead.model_validate(p) for p in items],
        meta=PageMeta(total=total, page=page, page_size=page_size),
    )


@router.get("/{protein_id}", response_model=ProteinDetail)
def get_protein(protein_id: str, db: Session = Depends(get_db)) -> ProteinDetail:
    protein = db.scalar(
        select(Protein)
        .where(Protein.id == protein_id)
        .options(selectinload(Protein.ptm_sites))
    )
    if protein is None:
        raise HTTPException(status_code=404, detail="Protein not found")
    return ProteinDetail.model_validate(protein)
