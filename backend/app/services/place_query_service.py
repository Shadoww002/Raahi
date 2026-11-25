"""SQLite query helpers for Place records."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db_models import PlaceORM
from app.models.place import Place, PlaceCategory


def load_places_from_db(
    db: Session,
    city_id: str,
    category: PlaceCategory | None = None,
) -> list[Place]:
    """Load Place models for a city from SQLite."""
    stmt = select(PlaceORM).where(PlaceORM.city == city_id)
    if category is not None:
        stmt = stmt.where(PlaceORM.category == category.value)
    rows = db.scalars(stmt).all()
    return [Place.model_validate_json(r.payload_json) for r in rows]


def get_place_from_db(db: Session, place_id: str) -> Place | None:
    """Fetch a single Place model by ID from SQLite."""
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
