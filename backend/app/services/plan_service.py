"""SQLite persistence service for generated itineraries."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.db_models import TripPlanORM
from app.models.plan import TripPlan


def save_plan(db: Session, plan: TripPlan, profile_id: str | None = None) -> TripPlan:
    """Persist a generated TripPlan into SQLite and return it with plan_id/timestamp."""
    now = datetime.now(timezone.utc)
    plan_id = plan.plan_id or f"plan_{uuid.uuid4().hex[:12]}"
    enriched = plan.model_copy(
        update={
            "plan_id": plan_id,
            "profile_id": profile_id or plan.profile_id,
            "created_at": now,
        }
    )
    row = TripPlanORM(
        plan_id=plan_id,
        profile_id=enriched.profile_id,
        city_id=enriched.city_id,
        duration_days=len(enriched.days),
        total_estimated_cost_inr=enriched.total_estimated_cost_inr,
        plan_json=enriched.model_dump_json(),
        created_at=now,
    )
    db.add(row)
    db.commit()
    return enriched


def get_plan(db: Session, plan_id: str) -> TripPlan | None:
    """Load a persisted TripPlan by ID."""
    row = db.get(TripPlanORM, plan_id)
    if row is None:
        return None
    return TripPlan.model_validate_json(row.plan_json)


def get_latest_plan_for_profile(db: Session, profile_id: str) -> TripPlan | None:
    """Fetch the most recently generated plan associated with a profile_id."""
    stmt = (
        select(TripPlanORM)
        .where(TripPlanORM.profile_id == profile_id)
        .order_by(TripPlanORM.created_at.desc())
        .limit(1)
    )
    row = db.scalars(stmt).first()
    if row is None:
        return None
    return TripPlan.model_validate_json(row.plan_json)


def update_saved_plan(db: Session, plan: TripPlan) -> TripPlan:
    """Overwrite an existing persisted TripPlan JSON payload."""
    row = db.get(TripPlanORM, plan.plan_id)
    if row is None:
        return save_plan(db, plan, profile_id=plan.profile_id)
    row.total_estimated_cost_inr = plan.total_estimated_cost_inr
    row.plan_json = plan.model_dump_json()
    db.commit()
    return plan
