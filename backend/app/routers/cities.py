"""City manifest and place preview endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids, load_city_config
from app.dependencies import get_db
from app.models.place import Place, PlaceCategory
from app.services.profile_service import get_city_place_stats, list_preview_places

router = APIRouter(prefix="/api", tags=["cities"])


@router.get("/cities")
def get_cities(db: Session = Depends(get_db)) -> list[dict]:
    """List all configured cities along with SQLite place counts."""
    results: list[dict] = []
    for city_id in list_city_ids():
        cfg = load_city_config(city_id)
        stats = get_city_place_stats(db, city_id)
        results.append(
            {
                "city_id": cfg.city_id,
                "display_name": cfg.display_name,
                "tagline": cfg.tagline,
                "state": cfg.state,
                "country": cfg.country,
                "currency": cfg.currency,
                "center": cfg.center.model_dump(),
                "zones": [z.model_dump() for z in cfg.zones],
                "stats": stats,
            }
        )
    return results


@router.get("/cities/{city_id}")
def get_city(city_id: str, db: Session = Depends(get_db)) -> dict:
    """Return city manifest and dataset stats for a single city."""
    try:
        cfg = load_city_config(city_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "city_id": cfg.city_id,
        "display_name": cfg.display_name,
        "tagline": cfg.tagline,
        "state": cfg.state,
        "country": cfg.country,
        "currency": cfg.currency,
        "center": cfg.center.model_dump(),
        "zones": [z.model_dump() for z in cfg.zones],
        "stats": get_city_place_stats(db, city_id),
    }


@router.get("/places/preview", response_model=list[Place])
def preview_places(
    city_id: str = Query(default="jaipur"),
    category: PlaceCategory | None = Query(default=None),
    limit: int = Query(default=6, ge=1, le=24),
    db: Session = Depends(get_db),
) -> list[Place]:
    """Return top-ranked places for Design System / onboarding preview cards."""
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    return list_preview_places(
        db,
        city_id=city_id,
        category=category.value if category else None,
        limit=limit,
    )
