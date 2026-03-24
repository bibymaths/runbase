"""Search route — cross-entity keyword search."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.core import Study
from app.models.jobs import Job
from app.models.ptm import Protein
from app.schemas.search import SearchRequest, SearchResponse, SearchResultItem

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search(req: SearchRequest, db: Session = Depends(get_db)) -> SearchResponse:
    results: list[SearchResultItem] = []
    offset = (req.page - 1) * req.page_size
    per_type = req.page_size  # cap per entity type; total is their sum

    if not req.entity_type or req.entity_type == "study":
        q = select(Study)
        if req.query:
            q = q.where(Study.name.ilike(f"%{req.query}%"))
        if req.modality:
            q = q.where(Study.modality == req.modality)
        for s in db.scalars(q.offset(offset).limit(per_type)).all():
            results.append(
                SearchResultItem(id=s.id, entity_type="study", title=s.name, subtitle=s.modality)
            )

    if not req.entity_type or req.entity_type == "protein":
        q = select(Protein)
        if req.query:
            q = q.where(
                Protein.name.ilike(f"%{req.query}%") | Protein.gene_name.ilike(f"%{req.query}%")
            )
        for p in db.scalars(q.offset(offset).limit(per_type)).all():
            results.append(
                SearchResultItem(id=p.id, entity_type="protein", title=p.name, subtitle=p.gene_name)
            )

    if not req.entity_type or req.entity_type == "job":
        q = select(Job)
        if req.status:
            q = q.where(Job.status == req.status)
        if req.query:
            q = q.where(Job.job_type.ilike(f"%{req.query}%"))
        for j in db.scalars(q.offset(offset).limit(per_type)).all():
            results.append(
                SearchResultItem(id=j.id, entity_type="job", title=j.job_type, subtitle=j.status)
            )

    return SearchResponse(
        items=results,
        total=len(results),
        page=req.page,
        page_size=req.page_size,
    )
