"""Thin HTTP route handlers for Dawai API v1 (Layer 2 Gateway).

Route handlers contain no business rules and no SQL beyond primary-key lookups,
bounded id IN (...) fetches, and the /health readiness probe.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..chat.service import handle_chat
from ..chat.triage.kb import TriageKB
from ..config import Settings, get_settings
from ..database import get_db
from ..engines.matcher import Matcher
from ..engines.safety import check_interactions, get_flags
from ..engines.serializers import detail_fields, summary_fields
from ..engines.substitute import find_alternatives
from ..engines.text_norm import normalize
from ..engines.vision import extract_from_image, resolve_extraction
from ..errors import CODE_FILE_TOO_LARGE, AppError
from ..models import DatasetMeta, Drug, DrugDuplicateAlias
from ..rag.retriever import HybridRetriever
from ..routers.drugs import router as categories_router
from ..routers.pharmacies import router as pharmacies_router
from ..schemas import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MIN_LIMIT,
    AlternativesResponse,
    ChatRequest,
    ChatResponse,
    Disclaimer,
    DrugDetail,
    DrugSummary,
    Envelope,
    HealthData,
    InteractionCheckResponse,
    RxExtractResponse,
    SearchItem,
    SearchResponse,
    sanitize_search_query,
    validate_barcode,
    validate_drug_id,
    validate_drug_id_list,
)
from ..security import RX_MAX_BODY_BYTES
from .deps import get_matcher, get_retriever, get_triage_kb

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
    q: str = Query(..., description="Drug name, active ingredient, or barcode / GS1 identifier"),
    limit: int = Query(DEFAULT_LIMIT, ge=MIN_LIMIT, le=MAX_LIMIT),
    page: int = Query(1, ge=1, le=20),
    dosage_form: str | None = Query(None, max_length=40),
    max_price: float | None = Query(None, gt=0, le=1000000),
    exclude_ingredient: str | None = Query(None, min_length=2, max_length=100),
    in_core_only: bool = Query(False),
    hide_unavailable: bool = Query(False),
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
):
    _require_db_ready(request)
    cleaned_q = sanitize_search_query(q)
    form_filter = dosage_form.strip().upper() if dosage_form and dosage_form.strip() else None
    excl_key = (
        normalize(exclude_ingredient, strip_definite_article=False).replace(" ", "")
        if exclude_ingredient and exclude_ingredient.strip()
        else None
    )
    has_filters = any(
        (form_filter, max_price is not None, excl_key, in_core_only, hide_unavailable)
    )
    offset = (page - 1) * limit
    target_count = offset + limit
    fetch_limit = min(max(target_count * 4, limit * 8), 500) if has_filters else min(target_count, 500)

    result = matcher.search(cleaned_q, limit=fetch_limit)
    normalized_barcode = None
    is_numeric_barcode = cleaned_q.isdigit() and 6 <= len(cleaned_q) <= 18
    is_gs1_barcode = "(01)" in cleaned_q or "\x1d" in cleaned_q or (
        cleaned_q.startswith("01") and len(cleaned_q) >= 16
    )
    if is_numeric_barcode or is_gs1_barcode:
        try:
            normalized_barcode = validate_barcode(cleaned_q)
        except AppError:
            pass
    barcode_rows = (
        list(
            db.scalars(
                select(Drug)
                .where(
                    Drug.barcode.in_((normalized_barcode, f"0{normalized_barcode}")),
                    Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)),
                )
                .order_by(Drug.in_core.desc(), Drug.id.asc())
                .limit(fetch_limit)
            )
        )
        if normalized_barcode is not None
        else []
    )
    barcode_ids = {drug.id for drug in barcode_rows}
    ids = [
        match.drug_id for match in result.items if match.drug_id not in barcode_ids
    ][:fetch_limit]
    rows = (
        {
            d.id: d
            for d in db.scalars(
                select(Drug).where(
                    Drug.id.in_(ids),
                    Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)),
                ).limit(fetch_limit)
            )
        }
        if ids
        else {}
    )
    settings = _request_settings(request)
    items: list[SearchItem] = []
    ranked_rows = [
        (drug, 100.0, "barcode") for drug in barcode_rows
    ] + [
        (rows[match.drug_id], match.score, match.matched_on)
        for match in result.items
        if match.drug_id in rows
    ]
    seen_ids: set[int] = set()
    for drug, score, matched_on in ranked_rows:
        if drug.id in seen_ids:
            continue
        seen_ids.add(drug.id)
        if in_core_only and not drug.in_core:
            continue
        if hide_unavailable and drug.unavailable:
            continue
        if form_filter and (drug.dosage_form or "").upper() != form_filter:
            continue
        if max_price is not None and (
            drug.price_missing or drug.price_egp is None or drug.price_egp > max_price
        ):
            continue
        if excl_key:
            drug_ings = [
                normalize(ing, strip_definite_article=False).replace(" ", "")
                for ing in (drug.active_ingredients or [])
            ]
            if any(excl_key in ing for ing in drug_ings):
                continue
        items.append(
            SearchItem(
                **summary_fields(
                    drug,
                    expose_image_urls=settings.expose_image_urls,
                    allowed_image_hosts=settings.allowed_image_host_set,
                ),
                match_score=round(score, 1),
                matched_on=matched_on,
                barcode=drug.barcode if (drug.barcode and drug.barcode.isdigit()) else None,
            )
        )
        if len(items) >= target_count:
            break

    page_items = items[offset:target_count]
    dym = None
    if result.did_you_mean_id and result.did_you_mean_id in rows:
        dym = rows[result.did_you_mean_id].name_en
    return Envelope(
        data=SearchResponse(
            query=cleaned_q,
            normalized_query=result.normalized_query,
            did_you_mean=dym,
            total=len(page_items),
            items=page_items,
        )
    )


@router.get("/drugs/by-barcode/{barcode}", response_model=Envelope[DrugDetail])
def drug_by_barcode(barcode: str, request: Request, db: Session = Depends(get_db)):
    _require_db_ready(request)
    validated = validate_barcode(barcode)
    drug = db.scalar(
        select(Drug)
        .where(
            Drug.barcode == validated,
            Drug.id.not_in(select(DrugDuplicateAlias.duplicate_drug_id)),
        )
        .order_by(Drug.in_core.desc(), Drug.id.asc())
        .limit(1)
    )
    if drug is None:
        raise AppError(404, "DRUG_NOT_FOUND", "Drug not found.")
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


@router.get("/interactions/check", response_model=Envelope[InteractionCheckResponse])
def interactions_check(
    request: Request,
    drug_ids: str = Query(..., description="Comma-separated drug IDs (2 to 10)"),
    db: Session = Depends(get_db),
):
    _require_db_ready(request)
    ids = validate_drug_id_list(drug_ids)
    rows = {d.id: d for d in db.scalars(select(Drug).where(Drug.id.in_(ids)))}
    if len(rows) != len(ids):
        raise AppError(404, "DRUG_NOT_FOUND", "One or more requested drugs were not found.")
    ordered_drugs = [rows[drug_id] for drug_id in ids]
    interactions = check_interactions(db, ordered_drugs)
    settings = _request_settings(request)
    checked_drugs = [
        DrugSummary(
            **summary_fields(
                d,
                expose_image_urls=settings.expose_image_urls,
                allowed_image_hosts=settings.allowed_image_host_set,
            )
        )
        for d in ordered_drugs
    ]
    return Envelope(
        data=InteractionCheckResponse(
            drug_ids=ids,
            checked_drugs=checked_drugs,
            total_interactions=len(interactions),
            has_contraindicated=any(it.severity == "CONTRAINDICATED" for it in interactions),
            interactions=interactions,
            disclaimer=Disclaimer(),
        )
    )


@router.post("/rx/extract", response_model=Envelope[RxExtractResponse])
async def rx_extract(
    request: Request,
    image: Annotated[UploadFile, File()],
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
):
    _require_db_ready(request)
    settings = _request_settings(request)
    try:
        chunks: list[bytes] = []
        total_bytes = 0
        while True:
            chunk = await image.read(65536)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > RX_MAX_BODY_BYTES:
                raise AppError(413, CODE_FILE_TOO_LARGE, "Request body is too large.")
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
    finally:
        await image.close()

    extraction = await extract_from_image(raw_bytes, settings)
    result = resolve_extraction(
        extraction,
        db,
        matcher,
        expose_image_urls=settings.expose_image_urls,
        allowed_image_hosts=settings.allowed_image_host_set,
    )
    return Envelope(data=result)


@router.post("/chat", response_model=Envelope[ChatResponse])
def chat(
    body: ChatRequest,
    request: Request,
    db: Session = Depends(get_db),
    matcher: Matcher = Depends(get_matcher),
    kb: TriageKB = Depends(get_triage_kb),
    retriever: HybridRetriever | None = Depends(get_retriever),
):
    return Envelope(
        data=handle_chat(
            db=db,
            matcher=matcher,
            kb=kb,
            settings=_request_settings(request),
            req=body,
            retriever=retriever,
        )
    )
