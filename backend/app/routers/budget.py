"""Owner-scoped API endpoints for pre-trip budget estimates and expense tracking."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import assert_owner, get_db, require_caller
from app.models.auth import CallerIdentity
from app.models.budget import (
    BudgetSummaryResponse,
    ExpenseCreateRequest,
    ExpenseItem,
)
from app.services.budget_service import (
    build_budget_summary,
    delete_expense,
    get_expense_owner,
    record_expense,
)
from app.services.plan_service import get_plan_with_owner

router = APIRouter(prefix="/api/budget", tags=["budget"])
logger = get_logger("routers.budget")

_write_rate_limit = rate_limit_dependency("writes", "rate_limit_writes_rpm")


@router.get("/{plan_id}", response_model=BudgetSummaryResponse)
def fetch_budget_summary(
    plan_id: str,
    buffer_pct: float | None = Query(default=None, ge=0.0, le=0.30),
    origin_id: str | None = Query(default=None),
    transport_option_id: str | None = Query(default=None),
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    """Return 5-category budget estimate and planned-vs-actual variance for an owned plan."""
    found = get_plan_with_owner(db, plan_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Plan not found.")
    plan, owner_id, _ = found
    assert_owner(owner_id, caller)
    try:
        return build_budget_summary(
            db,
            plan,
            buffer_pct=buffer_pct,
            origin_id=origin_id,
            transport_option_id=transport_option_id,
        )
    except ValueError as exc:
        logger.warning("Budget summary input error on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/expenses",
    response_model=ExpenseItem,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_write_rate_limit)],
)
def create_expense(
    req: ExpenseCreateRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> ExpenseItem:
    """Record a new in-trip expense linked to a caller-owned itinerary."""
    found = get_plan_with_owner(db, req.plan_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Plan not found.")
    plan, owner_id, _ = found
    assert_owner(owner_id, caller)
    try:
        return record_expense(db, req, plan, owner_id=caller.user_id)
    except ValueError as exc:
        logger.warning("Expense creation rejected on plan=%s: %s", req.plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete(
    "/expenses/{expense_id}",
    dependencies=[Depends(_write_rate_limit)],
)
def remove_expense(
    expense_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> dict[str, str | bool]:
    """Delete an in-trip expense entry owned by caller."""
    found = get_expense_owner(db, expense_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Expense not found.")
    owner_id, _ = found
    assert_owner(owner_id, caller)
    delete_expense(db, expense_id)
    return {"deleted": True, "expense_id": expense_id}
