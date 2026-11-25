"""Health & readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids
from app.config.settings import Settings
from app.dependencies import get_app_settings, get_db
from app.services.profile_service import get_city_place_stats

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check(
    settings: Settings = Depends(get_app_settings),
    db: Session = Depends(get_db),
) -> dict:
    """Return service status, city readiness, and whether an optional LLM key is set."""
    stats = get_city_place_stats(db, settings.default_city)
    return {
        "status": "ok",
        "app": settings.app_name,
        "tagline": settings.tagline,
        "default_city": settings.default_city,
        "available_cities": list_city_ids(),
        "places_loaded": stats["total"],
        "llm_configured": settings.llm_configured,
    }
