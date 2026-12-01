"""Public local/OSM pharmacy lookups independent of the medicine catalog database."""

from fastapi import APIRouter, Depends, Query, Request

from ..config import get_settings
from ..schemas import Envelope, NearbyPharmaciesResponse, PharmacyArea
from ..services.pharmacies import PharmacyService

router = APIRouter(prefix="/pharmacies", tags=["pharmacies"])


async def get_pharmacy_service(request: Request) -> PharmacyService:
    service = getattr(request.app.state, "pharmacy_service", None)
    if service is None:
        service = PharmacyService(getattr(request.app.state, "settings", None) or get_settings())
        request.app.state.pharmacy_service = service
    return service


@router.get("/nearby", response_model=Envelope[NearbyPharmaciesResponse])
async def nearby_pharmacies(
    lat: float = Query(..., ge=-90, le=90, allow_inf_nan=False),
    lon: float = Query(..., ge=-180, le=180, allow_inf_nan=False),
    radius: int = Query(3000),
    limit: int = Query(30),
    only_24_hours: bool = Query(False),
    only_delivery: bool = Query(False),
    service: PharmacyService = Depends(get_pharmacy_service),
):
    return Envelope(data=await service.nearby(
        lat, lon, radius, limit, only_24_hours=only_24_hours, only_delivery=only_delivery
    ))


@router.get("/areas", response_model=Envelope[list[PharmacyArea]])
async def pharmacy_areas(
    q: str = Query(..., min_length=2, max_length=120),
    service: PharmacyService = Depends(get_pharmacy_service),
):
    return Envelope(data=await service.areas(q))
