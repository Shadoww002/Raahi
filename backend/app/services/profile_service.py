"""Database service layer for owner-scoped traveler profiles and batched Place sync."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.db_models import PlaceORM, TripProfileORM
from app.models.place import Place
from app.models.profile import SavedTripProfile, TripProfileInput
from app.services.place_loader import load_places
from app.services.place_query_service import invalidate_places_cache

logger = get_logger("services.profile")


def sync_places_to_db(db: Session, city_id: str) -> int:
    """Idempotently sync validated CSV places for a city into SQLite/Postgres in batch."""
    places = load_places(city_id)
    existing_rows = {
        row.place_id: row
        for row in db.scalars(select(PlaceORM).where(PlaceORM.city == city_id)).all()
    }

    inserted = 0
    updated = 0
    for place in places:
        payload = place.model_dump_json()
        existing = existing_rows.get(place.place_id)
        if existing is not None:
            if existing.payload_json != payload:
                existing.name = place.name
                existing.category = place.category.value
                existing.subcategory = place.subcategory
                existing.lat = place.lat
                existing.lon = place.lon
                existing.area = place.area
                existing.budget_tier = place.budget_tier.value
                existing.popularity_rank_score = place.popularity_rank_score
                existing.verified = place.verified
                existing.confidence = place.confidence.value
                existing.payload_json = payload
                updated += 1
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
            inserted += 1

    # Remove stale rows deleted from cleaned CSVs
    valid_ids = {p.place_id for p in places}
    removed = 0
    for stale_id, stale_row in existing_rows.items():
        if stale_id not in valid_ids:
            db.delete(stale_row)
            removed += 1

    if inserted or updated or removed:
        db.commit()
        invalidate_places_cache(city_id)
        logger.info(
            "Synced places for city=%s total=%d inserted=%d updated=%d removed=%d",
            city_id,
            len(places),
            inserted,
            updated,
            removed,
        )
    return len(places)


def get_city_place_stats(db: Session, city_id: str) -> dict[str, int]:
    """Return total and per-category counts for a city stored in DB."""
    rows = db.execute(
        select(PlaceORM.category, func.count(PlaceORM.place_id))
        .where(PlaceORM.city == city_id)
        .group_by(PlaceORM.category)
    ).all()
    by_category = {str(cat): int(cnt) for cat, cnt in rows}
    verified = (
        db.scalar(
            select(func.count(PlaceORM.place_id)).where(
                PlaceORM.city == city_id, PlaceORM.verified.is_(True)
            )
        )
        or 0
    )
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
    """Return top-ranked Place records from DB for city highlight previews."""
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


def create_profile(
    db: Session,
    profile: TripProfileInput,
    *,
    owner_id: str = "",
    is_demo: bool = False,
) -> SavedTripProfile:
    """Persist a validated TripProfileInput scoped to owner_id."""
    now = datetime.now(timezone.utc)
    profile_id = f"prof_{uuid.uuid4().hex[:12]}"
    row = TripProfileORM(
        profile_id=profile_id,
        owner_id=owner_id,
        traveler_email=profile.traveler_email.strip().lower(),
        city_id=profile.city_id,
        traveler_name=profile.traveler_name,
        duration_days=profile.duration_days,
        group_type=profile.group_type.value,
        budget_tier=profile.budget_tier.value,
        parser_mode=profile.parser_mode.value,
        source_text=profile.source_text,
        is_demo=is_demo,
        profile_json=profile.model_dump_json(),
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _orm_to_saved_profile(row)


def get_profile_with_owner(db: Session, profile_id: str) -> tuple[SavedTripProfile, str] | None:
    """Fetch a saved trip profile paired with its owner_id."""
    row = db.get(TripProfileORM, profile_id)
    if row is None:
        return None
    return _orm_to_saved_profile(row), row.owner_id


def get_profile(db: Session, profile_id: str) -> SavedTripProfile | None:
    """Fetch a saved trip profile by ID."""
    found = get_profile_with_owner(db, profile_id)
    return found[0] if found else None


def list_profiles(
    db: Session,
    *,
    owner_id: str,
    limit: int = 20,
) -> list[SavedTripProfile]:
    """Return saved trip profiles belonging exclusively to `owner_id`, newest first."""
    stmt = (
        select(TripProfileORM)
        .where(TripProfileORM.owner_id == owner_id)
        .order_by(TripProfileORM.updated_at.desc())
        .limit(limit)
    )
    rows = db.scalars(stmt).all()
    return [_orm_to_saved_profile(r) for r in rows]


def update_profile(
    db: Session, profile_id: str, profile: TripProfileInput
) -> SavedTripProfile | None:
    """Update an existing saved trip profile."""
    row = db.get(TripProfileORM, profile_id)
    if row is None:
        return None
    row.city_id = profile.city_id
    row.traveler_name = profile.traveler_name
    row.traveler_email = profile.traveler_email.strip().lower()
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


def delete_profile(db: Session, profile_id: str) -> bool:
    """Delete a saved profile by ID."""
    row = db.get(TripProfileORM, profile_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True
