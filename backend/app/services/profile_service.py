"""Service layer for SQLite-backed traveler profiles and synced Place queries."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.db_models import PlaceORM, TripProfileORM
from app.models.place import Place
from app.models.profile import SavedTripProfile, TripProfileInput
from app.services.place_loader import load_places


def sync_places_to_db(db: Session, city_id: str) -> int:
    """Idempotently sync validated CSV places for a city into SQLite."""
    places = load_places(city_id)
    existing_ids = set(
        db.scalars(select(PlaceORM.place_id).where(PlaceORM.city == city_id)).all()
    )

    count_inserted = 0
    for place in places:
        payload = place.model_dump_json()
        if place.place_id in existing_ids:
            row = db.get(PlaceORM, place.place_id)
            if row is not None and row.payload_json != payload:
                row.name = place.name
                row.category = place.category.value
                row.subcategory = place.subcategory
                row.lat = place.lat
                row.lon = place.lon
                row.area = place.area
                row.budget_tier = place.budget_tier.value
                row.popularity_rank_score = place.popularity_rank_score
                row.verified = place.verified
                row.confidence = place.confidence.value
                row.payload_json = payload
        else:
            db.add(
                PlaceORM(
                    place_id=place.place_id,
                    city=place.city,
                    name=place.name,
                    category=place.category.value,
                    subcategory=place.subcategory,
                    lat=place.lat,
                    lon=place.lon,
                    area=place.area,
                    budget_tier=place.budget_tier.value,
                    popularity_rank_score=place.popularity_rank_score,
                    verified=place.verified,
                    confidence=place.confidence.value,
                    payload_json=payload,
                )
            )
            count_inserted += 1

    db.commit()
    return len(places)


def get_city_place_stats(db: Session, city_id: str) -> dict[str, int]:
    """Return total and per-category counts for a city stored in SQLite."""
    rows = db.execute(
        select(PlaceORM.category, func.count(PlaceORM.place_id))
        .where(PlaceORM.city == city_id)
        .group_by(PlaceORM.category)
    ).all()
    by_category = {str(cat): int(cnt) for cat, cnt in rows}
    verified = db.scalar(
        select(func.count(PlaceORM.place_id)).where(
            PlaceORM.city == city_id, PlaceORM.verified.is_(True)
        )
    ) or 0
    return {
        "total": sum(by_category.values()),
        "attraction": by_category.get("attraction", 0),
        "food": by_category.get("food", 0),
        "stay": by_category.get("stay", 0),
        "tip": by_category.get("tip", 0),
        "verified": int(verified),
    }


def list_preview_places(
    db: Session,
    city_id: str,
    category: str | None = None,
    limit: int = 12,
) -> list[Place]:
    """Return top-ranked Place records from SQLite for M1 design-system previews."""
    stmt = select(PlaceORM).where(PlaceORM.city == city_id)
    if category:
        stmt = stmt.where(PlaceORM.category == category)
    stmt = stmt.order_by(
        PlaceORM.verified.desc(),
        PlaceORM.popularity_rank_score.desc(),
        PlaceORM.name.asc(),
    ).limit(limit)
    rows = db.scalars(stmt).all()
    return [Place.model_validate_json(r.payload_json) for r in rows]


def _orm_to_saved_profile(row: TripProfileORM) -> SavedTripProfile:
    data = json.loads(row.profile_json)
    return SavedTripProfile(
        **data,
        profile_id=row.profile_id,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def create_profile(db: Session, profile: TripProfileInput) -> SavedTripProfile:
    """Persist a new validated TripProfileInput into SQLite."""
    now = datetime.now(timezone.utc)
    profile_id = f"prof_{uuid.uuid4().hex[:12]}"
    row = TripProfileORM(
        profile_id=profile_id,
        city_id=profile.city_id,
        traveler_name=profile.traveler_name,
        duration_days=profile.duration_days,
        group_type=profile.group_type.value,
        budget_tier=profile.budget_tier.value,
        parser_mode=profile.parser_mode.value,
        source_text=profile.source_text,
        profile_json=profile.model_dump_json(),
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _orm_to_saved_profile(row)


def get_profile(db: Session, profile_id: str) -> SavedTripProfile | None:
    """Fetch a saved trip profile by ID."""
    row = db.get(TripProfileORM, profile_id)
    if row is None:
        return None
    return _orm_to_saved_profile(row)


def list_profiles(
    db: Session,
    limit: int = 20,
    traveler_email: str | None = None,
) -> list[SavedTripProfile]:
    """Return saved trip profiles ordered most-recent first, optionally filtered by email."""
    fetch_limit = limit * 5 if traveler_email else limit
    stmt = select(TripProfileORM).order_by(TripProfileORM.updated_at.desc()).limit(fetch_limit)
    rows = db.scalars(stmt).all()
    profiles = [_orm_to_saved_profile(r) for r in rows]
    if traveler_email:
        target_email = traveler_email.strip().lower()
        profiles = [p for p in profiles if p.traveler_email.strip().lower() == target_email]
    return profiles[:limit]


def update_profile(
    db: Session, profile_id: str, profile: TripProfileInput
) -> SavedTripProfile | None:
    """Update an existing saved trip profile in SQLite."""
    row = db.get(TripProfileORM, profile_id)
    if row is None:
        return None
    row.city_id = profile.city_id
    row.traveler_name = profile.traveler_name
    row.duration_days = profile.duration_days
    row.group_type = profile.group_type.value
    row.budget_tier = profile.budget_tier.value
    row.parser_mode = profile.parser_mode.value
    row.source_text = profile.source_text
    row.profile_json = profile.model_dump_json()
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _orm_to_saved_profile(row)
