"""Pre-trip budget estimation and SQLite planned-vs-actual expense tracking service.

All variance and status calculations follow docs/concepts/M6-budget-and-expenses.md
so every number shown to the traveler is deterministic and auditable.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.budget_config import BudgetConfig, load_budget_config
from app.config.city_loader import load_city_config
from app.models.budget import (
    BudgetCategory,
    BudgetStatus,
    BudgetSummaryResponse,
    CategoryBudgetComparison,
    DayBudgetComparison,
    ExpenseCreateRequest,
    ExpenseItem,
    IntercityTransportSelection,
)
from app.models.db_models import ExpenseORM
from app.models.plan import TripPlan
from app.services.transport_service import (
    find_origin,
    load_transport_catalog,
    rank_transport_options,
)

_ORDERED_CATEGORIES: tuple[BudgetCategory, ...] = (
    BudgetCategory.STAY,
    BudgetCategory.FOOD,
    BudgetCategory.TRANSPORT,
    BudgetCategory.ENTRY,
    BudgetCategory.BUFFER,
)


def _to_expense_item(row: ExpenseORM) -> ExpenseItem:
    return ExpenseItem(
        expense_id=row.expense_id,
        plan_id=row.plan_id,
        day_number=row.day_number,
        category=BudgetCategory(row.category),
        title=row.title,
        amount_inr=row.amount_inr,
        note=row.note,
        created_at=row.created_at,
    )


def record_expense(
    db: Session,
    req: ExpenseCreateRequest,
    plan: TripPlan,
    *,
    owner_id: str = "",
) -> ExpenseItem:
    """Persist a validated expense item against an existing TripPlan."""
    max_day = max(1, len(plan.days))
    if req.day_number > max_day:
        raise ValueError(
            f"day_number {req.day_number} exceeds itinerary duration ({max_day} days)."
        )

    now = datetime.now(timezone.utc)
    expense_id = f"exp_{uuid.uuid4().hex[:12]}"
    row = ExpenseORM(
        expense_id=expense_id,
        owner_id=owner_id,
        plan_id=req.plan_id,
        day_number=req.day_number,
        category=req.category.value,
        title=req.title,
        amount_inr=req.amount_inr,
        note=req.note,
        created_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _to_expense_item(row)


def list_expenses(db: Session, plan_id: str) -> list[ExpenseItem]:
    """Load persisted expenses for a TripPlan ordered newest-first."""
    stmt = (
        select(ExpenseORM)
        .where(ExpenseORM.plan_id == plan_id)
        .order_by(ExpenseORM.created_at.desc(), ExpenseORM.expense_id.desc())
    )
    rows = db.scalars(stmt).all()
    return [_to_expense_item(r) for r in rows]


def get_expense_owner(db: Session, expense_id: str) -> tuple[str, str] | None:
    """Return (owner_id, plan_id) for an expense row, or None when absent."""
    row = db.get(ExpenseORM, expense_id)
    if row is None:
        return None
    return row.owner_id, row.plan_id


def delete_expense(db: Session, expense_id: str) -> bool:
    """Delete a persisted expense by ID. Returns False when not found."""
    row = db.get(ExpenseORM, expense_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True


def _utilization_pct(actual: int, planned: int) -> float:
    if planned > 0:
        return round((actual / planned) * 100.0, 1)
    return 100.0 if actual > 0 else 0.0


def _compute_status(actual: int, planned: int, warn_threshold_pct: float) -> BudgetStatus:
    if actual > planned:
        return BudgetStatus.OVER_BUDGET
    if planned > 0 and (actual / planned) >= warn_threshold_pct:
        return BudgetStatus.NEAR_LIMIT
    return BudgetStatus.ON_TRACK


def _resolve_intercity_selection(
    plan: TripPlan,
    origin_id: str | None,
    transport_option_id: str | None,
) -> IntercityTransportSelection | None:
    if not origin_id and not transport_option_id:
        return None
    if not origin_id or not transport_option_id:
        raise ValueError(
            "Both origin_id and transport_option_id must be provided together."
        )

    city_cfg = load_city_config(plan.city_id)
    catalog = load_transport_catalog(city_cfg)
    origin = find_origin(catalog, origin_id)
    if origin is None:
        raise ValueError(f"Unknown transport origin_id {origin_id!r} for {plan.city_id!r}.")

    ranked, _ = rank_transport_options(
        catalog=catalog,
        origin=origin,
        profile=plan.profile_used,
    )
    for item in ranked:
        if item.option.option_id == transport_option_id:
            return IntercityTransportSelection(
                origin_id=origin.origin_id,
                origin_name=origin.origin_name,
                option_id=item.option.option_id,
                title=item.option.title,
                round_trip_group_inr=item.estimated_round_trip_group_inr,
            )
    raise ValueError(
        f"Transport option {transport_option_id!r} not found on origin {origin.origin_id!r}."
    )


def build_budget_summary(
    db: Session,
    plan: TripPlan,
    *,
    buffer_pct: float | None = None,
    origin_id: str | None = None,
    transport_option_id: str | None = None,
    config: BudgetConfig | None = None,
) -> BudgetSummaryResponse:
    """Compute pre-trip estimate + planned-vs-actual variance dashboard for a TripPlan."""
    cfg = config or load_budget_config()
    eff_buffer_pct = (
        cfg.default_buffer_pct if buffer_pct is None else min(cfg.max_buffer_pct, max(0.0, buffer_pct))
    )

    intercity = _resolve_intercity_selection(plan, origin_id, transport_option_id)
    intercity_cost = intercity.round_trip_group_inr if intercity is not None else 0

    planned_stay = sum(day.stay_cost_inr for day in plan.days)
    planned_food = sum(day.food_cost_inr for day in plan.days)
    planned_local_transport = sum(day.transport_cost_inr for day in plan.days)
    planned_entry = sum(day.entry_cost_inr for day in plan.days)

    local_planned = planned_stay + planned_food + planned_local_transport + planned_entry
    planned_transport = planned_local_transport + intercity_cost
    core_planned = planned_stay + planned_food + planned_transport + planned_entry
    buffer_planned = round(core_planned * eff_buffer_pct)
    total_planned = core_planned + buffer_planned

    planned_by_cat: dict[BudgetCategory, int] = {
        BudgetCategory.STAY: planned_stay,
        BudgetCategory.FOOD: planned_food,
        BudgetCategory.TRANSPORT: planned_transport,
        BudgetCategory.ENTRY: planned_entry,
        BudgetCategory.BUFFER: buffer_planned,
    }

    expenses = list_expenses(db, plan.plan_id)
    actual_by_cat: dict[BudgetCategory, int] = {c: 0 for c in _ORDERED_CATEGORIES}
    actual_by_day: dict[int, int] = {d.day_number: 0 for d in plan.days}

    for exp in expenses:
        actual_by_cat[exp.category] += exp.amount_inr
        actual_by_day[exp.day_number] = actual_by_day.get(exp.day_number, 0) + exp.amount_inr

    categories: list[CategoryBudgetComparison] = []
    for cat in _ORDERED_CATEGORIES:
        p_amt = planned_by_cat[cat]
        a_amt = actual_by_cat[cat]
        categories.append(
            CategoryBudgetComparison(
                category=cat,
                label=cfg.category_labels.get(cat.value, cat.value.title()),
                planned_inr=p_amt,
                actual_inr=a_amt,
                variance_inr=a_amt - p_amt,
                utilization_pct=_utilization_pct(a_amt, p_amt),
                status=_compute_status(a_amt, p_amt, cfg.warn_threshold_pct),
                is_estimate=True,
            )
        )

    day_comparisons = [
        DayBudgetComparison(
            day_number=day.day_number,
            title=day.title,
            planned_inr=day.estimated_total_inr,
            actual_inr=actual_by_day.get(day.day_number, 0),
            variance_inr=actual_by_day.get(day.day_number, 0) - day.estimated_total_inr,
        )
        for day in plan.days
    ]

    total_actual = sum(actual_by_cat.values())
    remaining = total_planned - total_actual
    overall_util = _utilization_pct(total_actual, total_planned)
    overall_status = _compute_status(total_actual, total_planned, cfg.warn_threshold_pct)

    trip_budget_cap = (
        plan.profile_used.total_budget_inr
        if plan.profile_used.total_budget_inr is not None
        else plan.profile_used.daily_budget_inr * max(1, len(plan.days))
    )
    cap_headroom = trip_budget_cap - total_planned

    alerts: list[str] = []
    for comp in categories:
        if comp.status == BudgetStatus.OVER_BUDGET:
            alerts.append(
                f"{comp.label} is over planned estimate by ₹{comp.variance_inr:,} "
                f"(₹{comp.actual_inr:,} vs ₹{comp.planned_inr:,})."
            )
        elif comp.status == BudgetStatus.NEAR_LIMIT and comp.actual_inr > 0:
            alerts.append(
                f"{comp.label} has reached {comp.utilization_pct:.0f}% of its estimate."
            )

    if cap_headroom < 0:
        alerts.append(
            f"Pre-trip estimate + {round(eff_buffer_pct * 100)}% buffer exceeds your profile budget cap "
            f"by ₹{abs(cap_headroom):,}."
        )

    return BudgetSummaryResponse(
        plan_id=plan.plan_id,
        city_id=plan.city_id,
        duration_days=len(plan.days),
        group_size=plan.profile_used.group_size,
        trip_budget_cap_inr=trip_budget_cap,
        buffer_pct=eff_buffer_pct,
        local_planned_inr=local_planned,
        intercity_transport_inr=intercity_cost,
        buffer_planned_inr=buffer_planned,
        total_planned_inr=total_planned,
        total_actual_inr=total_actual,
        remaining_inr=remaining,
        utilization_pct=overall_util,
        overall_status=overall_status,
        cap_headroom_inr=cap_headroom,
        intercity_selection=intercity,
        categories=categories,
        days=day_comparisons,
        expenses=expenses,
        alerts=alerts,
    )
