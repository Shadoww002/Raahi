"""SQLite/PostgreSQL query helpers and cached read layer for Place records."""

from __future__ import annotations

import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db_models import PlaceORM
from app.models.place import Place, PlaceCategory

_CACHE_LOCK = threading.Lock()
_PLACES_CACHE: dict[tuple[str, str], list[Place]] = {}


def invalidate_places_cache(city_id: str | None = None) -> None:
    """Clear cached place models globally or for a single city after re-sync."""
    with _CACHE_LOCK:
        if city_id is None:
            _PLACES_CACHE.clear()
        else:
            for key in list(_PLACES_CACHE):
                if key[1] == city_id:
                    _PLACES_CACHE.pop(key, None)


def _db_cache_scope(db: Session) -> str:
    bind = db.get_bind()
    return str(getattr(bind, "url", id(bind)))


def load_places_from_db(
    db: Session,
    city_id: str,
    category: PlaceCategory | None = None,
) -> list[Place]:
    """Load Place models for a city with safe in-memory caching across identical datasets."""
    scope = _db_cache_scope(db)
    cache_key = (scope, city_id)
    with _CACHE_LOCK:
        cached = _PLACES_CACHE.get(cache_key)

    if cached is None:
        stmt = select(PlaceORM).where(PlaceORM.city == city_id)
        rows = db.scalars(stmt).all()
        cached = [Place.model_validate_json(r.payload_json) for r in rows]
        if cached:
            with _CACHE_LOCK:
                _PLACES_CACHE[cache_key] = cached

    if category is None:
        return list(cached)
    return [p for p in cached if p.category == category]


def get_place_from_db(db: Session, place_id: str) -> Place | None:
    """Fetch a single Place model by ID from DB."""
    row = db.get(PlaceORM, place_id)
    if row is None:
        return None
    return Place.model_validate_json(row.payload_json)


def list_anchor_places(db: Session, city_id: str, limit: int = 10) -> list[Place]:
    """Return top notable attractions for 'Near Stop' spatial anchoring."""
    stmt = (
        select(PlaceORM)
        .where(
            PlaceORM.city == city_id,
            PlaceORM.category == PlaceCategory.ATTRACTION.value,
        )
        .order_by(PlaceORM.popularity_rank_score.desc(), PlaceORM.name.asc())
        .limit(limit)
    )
    rows = db.scalars(stmt).all()
    return [Place.model_validate_json(r.payload_json) for r in rows]
