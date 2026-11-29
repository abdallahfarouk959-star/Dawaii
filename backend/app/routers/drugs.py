"""Patient category browsing endpoints; catalog queries live in the service."""

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..engines.serializers import summary_fields
from ..errors import AppError
from ..schemas import CategoryDrugPage, DrugCategory, DrugSummary, Envelope
from ..services.categories import CATEGORIES, CATEGORY_BY_SLUG, category_counts, category_drug_page

router = APIRouter()


def _require_db_ready(request: Request) -> None:
    if getattr(request.app.state, "db_ready", True) is False:
        raise AppError(503, "SERVICE_UNAVAILABLE", "Catalog is temporarily unavailable.")


@router.get("/categories", response_model=Envelope[list[DrugCategory]])
def categories(request: Request, db: Session = Depends(get_db)):
    _require_db_ready(request)
    counts = category_counts(db)
    return Envelope(data=[
        DrugCategory(
            slug=category.slug,
            name_ar=category.name_ar,
            name_en=category.name_en,
            description_ar=category.description_ar,
            icon_key=category.icon_key,
            core_count=counts[category.slug]["core"],
            total_count=counts[category.slug]["total"],
        )
        for category in CATEGORIES
    ])


@router.get("/categories/{slug}/drugs", response_model=Envelope[CategoryDrugPage])
def category_drugs(
    slug: str,
    request: Request,
    page: int = Query(1, ge=1, le=10000),
    limit: int = Query(20, ge=1, le=100),
    core_only: bool = Query(True),
    db: Session = Depends(get_db),
):
    _require_db_ready(request)
    if slug not in CATEGORY_BY_SLUG:
        raise AppError(404, "CATEGORY_NOT_FOUND", "Drug category not found.")
    total, drugs = category_drug_page(db, slug, page=page, limit=limit, core_only=core_only)
    settings = getattr(request.app.state, "settings", None) or get_settings()
    return Envelope(data=CategoryDrugPage(
        slug=slug,
        page=page,
        limit=limit,
        core_only=core_only,
        total=total,
        total_pages=(total + limit - 1) // limit,
        items=[
            DrugSummary(**summary_fields(
                drug,
                expose_image_urls=settings.expose_image_urls,
                allowed_image_hosts=settings.allowed_image_host_set,
            ))
            for drug in drugs
        ],
    ))
