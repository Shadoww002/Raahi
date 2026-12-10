"""Database persistence service for owner-scoped itineraries, revisions, stops, and read-only share links."""

from __future__ import annotations

import json
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.db_models import PlanDayStopORM, TripPlanORM
from app.models.plan import TripPlan

logger = get_logger("services.plan")
_MAX_UNDO_HISTORY = 10


def _sync_normalized_stops(db: Session, plan: TripPlan) -> None:
    """Mirror TripPlan day stops cleanly into normalized plan_stops rows."""
    db.execute(delete(PlanDayStopORM).where(PlanDayStopORM.plan_id == plan.plan_id))
    for day in plan.days:
        for stop in day.stops:
            stop_row_id = f"{plan.plan_id}:d{day.day_number}:s{stop.order_index}"
            db.add(
                PlanDayStopORM(
                    id=stop_row_id,
                    plan_id=plan.plan_id,
                    day_number=day.day_number,
                    order_index=stop.order_index,
                    place_id=stop.place.place_id,
                    role=stop.role.value,
                    arrival_min=stop.arrival_min,
                    departure_min=stop.departure_min,
                    locked=bool(getattr(stop, "locked", False)),
                    status=str(getattr(stop, "status", "pending") or "pending"),
                )
            )


def save_plan(
    db: Session,
    plan: TripPlan,
    profile_id: str | None = None,
    *,
    owner_id: str = "",
    is_demo: bool = False,
) -> TripPlan:
    """Persist a generated TripPlan scoped to owner_id and return enriched plan."""
    now = datetime.now(timezone.utc)
    plan_id = plan.plan_id or f"plan_{uuid.uuid4().hex[:12]}"
    enriched = plan.model_copy(
        update={
            "plan_id": plan_id,
            "profile_id": profile_id or plan.profile_id,
            "created_at": now,
            "version": 1,
            "can_undo": False,
        }
    )
    row = TripPlanORM(
        plan_id=plan_id,
        owner_id=owner_id,
        profile_id=enriched.profile_id,
        city_id=enriched.city_id,
        duration_days=len(enriched.days),
        total_estimated_cost_inr=enriched.total_estimated_cost_inr,
        version=1,
        is_demo=is_demo or enriched.demo_mode,
        history_json="[]",
        plan_json=enriched.model_dump_json(),
        created_at=now,
    )
    db.add(row)
    db.flush()
    _sync_normalized_stops(db, enriched)
    db.commit()
    return enriched


def get_plan_with_owner(db: Session, plan_id: str) -> tuple[TripPlan, str, str | None] | None:
    """Fetch (TripPlan, owner_id, share_token) by plan_id."""
    row = db.get(TripPlanORM, plan_id)
    if row is None:
        return None
    plan = TripPlan.model_validate_json(row.plan_json)
    history = json.loads(row.history_json or "[]")
    plan = plan.model_copy(
        update={
            "version": row.version,
            "can_undo": len(history) > 0,
            "share_token": row.share_token,
        }
    )
    return plan, row.owner_id, row.share_token


def get_plan(db: Session, plan_id: str) -> TripPlan | None:
    """Load a persisted TripPlan by ID."""
    found = get_plan_with_owner(db, plan_id)
    return found[0] if found else None


def get_latest_plan_for_profile(
    db: Session,
    profile_id: str,
    *,
    owner_id: str | None = None,
) -> TripPlan | None:
    """Fetch the most recently generated plan associated with a profile_id."""
    stmt = select(TripPlanORM).where(TripPlanORM.profile_id == profile_id)
    if owner_id is not None:
        stmt = stmt.where(TripPlanORM.owner_id == owner_id)
    stmt = stmt.order_by(TripPlanORM.created_at.desc()).limit(1)
    row = db.scalars(stmt).first()
    if row is None:
        return None
    found = get_plan_with_owner(db, row.plan_id)
    return found[0] if found else None


def list_plans_for_owner(db: Session, *, owner_id: str, limit: int = 20) -> list[TripPlan]:
    """List saved itineraries owned by `owner_id`, newest first."""
    stmt = (
        select(TripPlanORM)
        .where(TripPlanORM.owner_id == owner_id)
        .order_by(TripPlanORM.created_at.desc())
        .limit(limit)
    )
    rows = db.scalars(stmt).all()
    results: list[TripPlan] = []
    for row in rows:
        plan = TripPlan.model_validate_json(row.plan_json)
        history = json.loads(row.history_json or "[]")
        results.append(
            plan.model_copy(
                update={
                    "version": row.version,
                    "can_undo": len(history) > 0,
                    "share_token": row.share_token,
                }
            )
        )
    return results


def update_saved_plan(
    db: Session,
    plan: TripPlan,
    *,
    push_history: bool = True,
) -> TripPlan:
    """Update a persisted TripPlan and store previous snapshot for Undo."""
    row = db.get(TripPlanORM, plan.plan_id)
    if row is None:
        return save_plan(db, plan, profile_id=plan.profile_id)

    history: list[str] = json.loads(row.history_json or "[]")
    if push_history and row.plan_json:
        history.append(row.plan_json)
        history = history[-_MAX_UNDO_HISTORY:]

    next_version = row.version + 1
    enriched = plan.model_copy(
        update={
            "version": next_version,
            "can_undo": len(history) > 0,
            "share_token": row.share_token,
        }
    )
    row.city_id = enriched.city_id
    row.duration_days = len(enriched.days)
    row.total_estimated_cost_inr = enriched.total_estimated_cost_inr
    row.version = next_version
    row.history_json = json.dumps(history)
    row.plan_json = enriched.model_dump_json()
    _sync_normalized_stops(db, enriched)
    db.commit()
    return enriched


def undo_saved_plan(db: Session, plan_id: str) -> TripPlan | None:
    """Restore the most recent prior snapshot of a TripPlan."""
    row = db.get(TripPlanORM, plan_id)
    if row is None:
        return None
    history: list[str] = json.loads(row.history_json or "[]")
    if not history:
        return None
    prev_json = history.pop()
    prev_plan = TripPlan.model_validate_json(prev_json)
    next_version = row.version + 1
    restored = prev_plan.model_copy(
        update={
            "version": next_version,
            "can_undo": len(history) > 0,
            "share_token": row.share_token,
        }
    )
    row.city_id = restored.city_id
    row.duration_days = len(restored.days)
    row.total_estimated_cost_inr = restored.total_estimated_cost_inr
    row.version = next_version
    row.history_json = json.dumps(history)
    row.plan_json = restored.model_dump_json()
    _sync_normalized_stops(db, restored)
    db.commit()
    return restored


def create_or_get_share_token(db: Session, plan_id: str) -> str | None:
    """Create or return an opaque read-only share token for a saved TripPlan."""
    row = db.get(TripPlanORM, plan_id)
    if row is None:
        return None
    if not row.share_token:
        row.share_token = f"shr_{secrets.token_urlsafe(16)}"
        db.commit()
    return row.share_token


def sanitize_shared_plan(plan: TripPlan) -> TripPlan:
    """Strip private personal fields from a read-only shared plan."""
    sanitized_profile = plan.profile_used.model_copy(
        update={
            "traveler_name": "Shared Traveller",
            "traveler_email": "",
            "source_text": "",
        }
    )
    return plan.model_copy(
        update={
            "profile_id": None,
            "profile_used": sanitized_profile,
            "can_undo": False,
            "is_read_only": True,
        }
    )


def get_plan_by_share_token(db: Session, share_token: str) -> TripPlan | None:
    """Resolve an unguessable share token to a sanitized read-only TripPlan."""
    stmt = select(TripPlanORM).where(TripPlanORM.share_token == share_token)
    row = db.scalars(stmt).first()
    if row is None:
        return None
    plan = TripPlan.model_validate_json(row.plan_json)
    return sanitize_shared_plan(plan)
