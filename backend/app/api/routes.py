"""Thin HTTP route handlers for Dawai API v1 (Layer 2 Gateway).

Route handlers contain no business rules and no SQL beyond primary-key lookups,
bounded id IN (...) fetches, and the /health readiness probe.
"""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..database import get_db
from ..engines.matcher import Matcher
from ..engines.safety import get_flags
from ..engines.serializers import detail_fields, summary_fields
from ..engines.substitute import find_alternatives
from ..errors import AppError
from ..models import DatasetMeta, Drug
from ..routers.drugs import router as categories_router
from ..routers.pharmacies import router as pharmacies_router
from ..schemas import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MIN_LIMIT,
    AlternativesResponse,
    Disclaimer,
    DrugDetail,
    Envelope,
    HealthData,
    SearchItem,
    SearchResponse,
    sanitize_search_query,
    validate_drug_id,
)
from .deps import get_matcher

router = APIRouter()
router.include_router(categories_router)
router.include_router(pharmacies_router)


def _request_settings(request: Request) -> Settings:
    return getattr(request.app.state, "settings", None) or get_settings()


def _require_db_ready(request: Request) -> None:
    if getattr(request.app.state, "db_ready", True) is False:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Catalog is temporarily unavailable.")


def _get_drug(db: Session, drug_id: int) -> Drug:
    validated_id = validate_drug_id(drug_id)
    drug = db.get(Drug, validated_id)
    if drug is None:
        raise AppError(404, "DRUG_NOT_FOUND", "Drug not found.")
    return drug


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
            status="ok",
            database=True,
            drug_count=count,
            data_version=meta.version if meta else None,
            data_source=meta.data_source if meta else None,
            data_updated_at=(
                meta.data_updated_at.isoformat() if meta and meta.data_updated_at else None
            ),
        )
    except SQLAlchemyError:
        data = HealthData(
            status="degraded",
            database=False,
            drug_count=0,
            data_version=None,
            data_source=None,
            data_updated_at=None,
        )
    return Envelope(data=data)


@router.get("/drugs/search", response_model=Envelope[SearchResponse])
def search(
    request: Request,
    q: str = Query(..., description="Drug name in Arabic or English"),
    limit: int = Query(DEFAULT_LIMIT, ge=MIN_LIMIT, le=MAX_LIMIT),
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
):
    _require_db_ready(request)
    cleaned_q = sanitize_search_query(q)
    result = matcher.search(cleaned_q, limit=limit)
    ids = [m.drug_id for m in result.items][:limit]
    rows = (
        {d.id: d for d in db.scalars(select(Drug).where(Drug.id.in_(ids)).limit(limit))}
        if ids
        else {}
    )
    settings = _request_settings(request)
    items = [
        SearchItem(
            **summary_fields(
                rows[m.drug_id],
                expose_image_urls=settings.expose_image_urls,
                allowed_image_hosts=settings.allowed_image_host_set,
            ),
            match_score=round(m.score, 1),
            matched_on=m.matched_on,
        )
        for m in result.items
        if m.drug_id in rows
    ]
    dym = None
    if result.did_you_mean_id and result.did_you_mean_id in rows:
        dym = rows[result.did_you_mean_id].name_en
    return Envelope(
        data=SearchResponse(
            query=cleaned_q,
            normalized_query=result.normalized_query,
            did_you_mean=dym,
            total=len(items),
            items=items,
        )
    )


@router.get("/drugs/{drug_id}", response_model=Envelope[DrugDetail])
def drug_detail(drug_id: int, request: Request, db: Session = Depends(get_db)):
    _require_db_ready(request)
    drug = _get_drug(db, drug_id)
    settings = _request_settings(request)
    return Envelope(
        data=DrugDetail(
            **detail_fields(
                drug,
                expose_image_urls=settings.expose_image_urls,
                allowed_image_hosts=settings.allowed_image_host_set,
            )
        )
    )


@router.get("/drugs/{drug_id}/alternatives", response_model=Envelope[AlternativesResponse])
def alternatives(drug_id: int, request: Request, db: Session = Depends(get_db)):
    _require_db_ready(request)
    drug = _get_drug(db, drug_id)
    settings = _request_settings(request)
    res = find_alternatives(
        db,
        drug,
        expose_image_urls=settings.expose_image_urls,
        allowed_image_hosts=settings.allowed_image_host_set,
    )
    return Envelope(
        data=AlternativesResponse(
            drug=DrugDetail(
                **detail_fields(
                    drug,
                    expose_image_urls=settings.expose_image_urls,
                    allowed_image_hosts=settings.allowed_image_host_set,
                )
            ),
            safety_flags=get_flags(db, drug),
            equivalents=res.equivalents,
            related_options=res.related,
            therapeutic_alternatives=res.therapeutic,
            equivalents_note=res.note,
            insufficient_reason=res.reason,
            disclaimer=Disclaimer(),
        )
    )


@router.post("/rx/extract")
async def rx_extract():
    """Reserved: prescription reading is not implemented yet (PRD Feature 5, H3)."""
    raise AppError(501, "NOT_IMPLEMENTED", "Prescription reading is not available yet.")


@router.post("/chat")
async def chat():
    """Reserved: chat assistant is not implemented yet (Phase 2)."""
    raise AppError(501, "NOT_IMPLEMENTED", "The chat assistant is not available yet.")
