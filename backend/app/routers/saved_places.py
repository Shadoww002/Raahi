"""Owner-scoped endpoints for saving / bookmarking places in a Trip Workspace."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rate_limit import rate_limit_dependency
from app.dependencies import get_db, require_caller
from app.models.assistant import SavedPlaceCreateRequest, SavedPlaceItem
from app.models.auth import CallerIdentity
from app.models.db_models import SavedPlaceORM
from app.services.place_query_service import get_place_from_db

router = APIRouter(prefix="/api/saved-places", tags=["saved-places"])
_write_rate_limit = rate_limit_dependency("saved_places", "rate_limit_writes_rpm")


@router.get("", response_model=list[SavedPlaceItem])
def list_saved_places(
    city_id: str | None = Query(default=None),
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> list[SavedPlaceItem]:
    """List saved bookmarks belonging to the current caller."""
    stmt = select(SavedPlaceORM).where(SavedPlaceORM.owner_id == caller.user_id)
    if city_id:
        stmt = stmt.where(SavedPlaceORM.city_id == city_id)
    stmt = stmt.order_by(SavedPlaceORM.created_at.desc())
    rows = db.scalars(stmt).all()

    items: list[SavedPlaceItem] = []
    for row in rows:
        place = get_place_from_db(db, row.place_id)
        if place is None:
            continue
        items.append(
            SavedPlaceItem(
                id=row.id,
                city_id=row.city_id,
                place_id=row.place_id,
                note=row.note,
                created_at=row.created_at.isoformat(),
                place=place,
            )
        )
    return items


@router.post(
    "",
    response_model=SavedPlaceItem,
    dependencies=[Depends(_write_rate_limit)],
)
def save_place_bookmark(
    req: SavedPlaceCreateRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> SavedPlaceItem:
    """Bookmark a place for the authenticated traveler (idempotent per owner+place)."""
    place = get_place_from_db(db, req.place_id)
    if place is None:
        raise HTTPException(status_code=404, detail="Place not found.")

    existing = db.scalar(
        select(SavedPlaceORM).where(
            SavedPlaceORM.owner_id == caller.user_id,
            SavedPlaceORM.place_id == req.place_id,
        )
    )
    if existing is not None:
        if req.note:
            existing.note = req.note
            db.commit()
            db.refresh(existing)
        return SavedPlaceItem(
            id=existing.id,
            city_id=existing.city_id,
            place_id=existing.place_id,
            note=existing.note,
            created_at=existing.created_at.isoformat(),
            place=place,
        )

    row = SavedPlaceORM(
        id=f"sav_{uuid.uuid4().hex[:12]}",
        owner_id=caller.user_id,
        city_id=place.city or req.city_id,
        place_id=req.place_id,
        note=req.note,
        created_at=datetime.now(timezone.utc),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return SavedPlaceItem(
        id=row.id,
        city_id=row.city_id,
        place_id=row.place_id,
        note=row.note,
        created_at=row.created_at.isoformat(),
        place=place,
    )


@router.delete(
    "/{place_id}",
    dependencies=[Depends(_write_rate_limit)],
)
def remove_saved_place(
    place_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> dict[str, bool | str]:
    """Remove a saved bookmark owned by caller."""
    row = db.scalar(
        select(SavedPlaceORM).where(
            SavedPlaceORM.owner_id == caller.user_id,
            SavedPlaceORM.place_id == place_id,
        )
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Saved place not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "place_id": place_id}
