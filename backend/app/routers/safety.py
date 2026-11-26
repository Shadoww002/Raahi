"""API endpoint serving city-agnostic safety helplines, cautions, and scam alerts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.config.city_loader import list_city_ids, load_city_config
from app.models.safety import CitySafetyResponse
from app.services.safety_service import load_city_safety

router = APIRouter(prefix="/api/safety", tags=["safety"])


@router.get("", response_model=CitySafetyResponse)
def get_city_safety(city_id: str = Query(default="jaipur")) -> CitySafetyResponse:
    """Return curated emergency numbers, area cautions, and scam warnings."""
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    city_cfg = load_city_config(city_id)
    try:
        return load_city_safety(city_cfg)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
