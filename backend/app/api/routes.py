from fastapi import APIRouter, Depends, Query, Request, UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..database import get_db
from ..engines.matcher import Matcher
from ..engines.safety import get_flags
from ..engines.serializers import detail_fields, summary_fields
from ..engines.substitute import find_alternatives
from ..errors import AppError
from ..models import DatasetMeta, Drug
from ..schemas import (
    AlternativesResponse,
    Disclaimer,
    DrugDetail,
    Envelope,
    HealthData,
    SearchItem,
    SearchResponse,
)
from .deps import get_matcher

router = APIRouter()


@router.get("/health", response_model=Envelope[HealthData])
def health(request: Request, db: Session = Depends(get_db)):
    if getattr(request.app.state, "db_ready", True) is False:
        return Envelope(
            data=HealthData(
                status="degraded",
                database=False,
                drug_count=0,
                data_version=None,
                data_source=None,
                data_updated_at=None,
            )
        )
    try:
        db.execute(text("SELECT 1"))
        count = db.scalar(select(func.count()).select_from(Drug)) or 0
        meta = db.get(DatasetMeta, 1)
        data = HealthData(
            status="ok", database=True, drug_count=count,
            data_version=meta.version if meta else None,
            data_source=meta.data_source if meta else None,
            data_updated_at=meta.data_updated_at.isoformat() if meta and meta.data_updated_at else None,
        )
    except SQLAlchemyError:
        data = HealthData(status="degraded", database=False, drug_count=0,
                          data_version=None, data_source=None, data_updated_at=None)
    return Envelope(data=data)


@router.get("/drugs/search", response_model=Envelope[SearchResponse])
def search(
    q: str = Query(..., description="Drug name in Arabic or English"),
    limit: int = Query(10, ge=1, le=25),
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
):
    if len(q.strip()) < 2:
        raise AppError(422, "QUERY_TOO_SHORT", "Query must be at least 2 characters.",
                       [{"field": "q", "message": "Minimum length is 2"}])
    result = matcher.search(q, limit=limit)
    ids = [m.drug_id for m in result.items]
    rows = {d.id: d for d in db.scalars(select(Drug).where(Drug.id.in_(ids)))} if ids else {}
    items = [
        SearchItem(**summary_fields(rows[m.drug_id]), match_score=round(m.score, 1), matched_on=m.matched_on)
        for m in result.items if m.drug_id in rows
    ]
    dym = None
    if result.did_you_mean_id and result.did_you_mean_id in rows:
        dym = rows[result.did_you_mean_id].name_en
    return Envelope(data=SearchResponse(
        query=q, normalized_query=result.normalized_query, did_you_mean=dym,
        total=len(items), items=items))


def _get_drug(db: Session, drug_id: int) -> Drug:
    drug = db.get(Drug, drug_id)
    if drug is None:
        raise AppError(404, "DRUG_NOT_FOUND", "Drug not found.")
    return drug


@router.get("/drugs/{drug_id}", response_model=Envelope[DrugDetail])
def drug_detail(drug_id: int, db: Session = Depends(get_db)):
    return Envelope(data=DrugDetail(**detail_fields(_get_drug(db, drug_id))))


@router.get("/drugs/{drug_id}/alternatives", response_model=Envelope[AlternativesResponse])
def alternatives(drug_id: int, db: Session = Depends(get_db)):
    drug = _get_drug(db, drug_id)
    res = find_alternatives(db, drug)
    return Envelope(data=AlternativesResponse(
        drug=DrugDetail(**detail_fields(drug)),
        safety_flags=get_flags(db, drug),
        equivalents=res.equivalents,
        related_options=res.related,
        therapeutic_alternatives=res.therapeutic,
        equivalents_note=res.note,
        insufficient_reason=res.reason,
        disclaimer=Disclaimer(),
    ))


@router.post("/rx/extract")
async def rx_extract(image: UploadFile):
    """Reserved: prescription reading is not implemented yet (PRD Feature 5)."""
    raise AppError(501, "NOT_IMPLEMENTED", "Prescription reading is not available yet.")


@router.post("/chat")
async def chat():
    """Reserved: chat assistant is not implemented yet (Phase 2)."""
    raise AppError(501, "NOT_IMPLEMENTED", "The chat assistant is not available yet.")

