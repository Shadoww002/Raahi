"""API endpoints for pre-trip budget estimates and expense tracking."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.budget import (
    BudgetSummaryResponse,
    ExpenseCreateRequest,
    ExpenseItem,
)
from app.services.budget_service import (
    build_budget_summary,
    delete_expense,
    record_expense,
)
from app.services.plan_service import get_plan

router = APIRouter(prefix="/api/budget", tags=["budget"])


@router.get("/{plan_id}", response_model=BudgetSummaryResponse)
def fetch_budget_summary(
    plan_id: str,
    buffer_pct: float | None = Query(default=None, ge=0.0, le=0.30),
    origin_id: str | None = Query(default=None),
    transport_option_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> BudgetSummaryResponse:
    """Return 5-category pre-trip budget estimate and planned-vs-actual variance."""
    plan = get_plan(db, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id!r} not found.")
    try:
        return build_budget_summary(
            db,
            plan,
            buffer_pct=buffer_pct,
            origin_id=origin_id,
            transport_option_id=transport_option_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/expenses", response_model=ExpenseItem, status_code=status.HTTP_201_CREATED)
def create_expense(
    req: ExpenseCreateRequest,
    db: Session = Depends(get_db),
) -> ExpenseItem:
    """Record a new in-trip expense linked to a saved itinerary."""
    plan = get_plan(db, req.plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Plan {req.plan_id!r} not found.")
    try:
        return record_expense(db, req, plan)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/expenses/{expense_id}")
def remove_expense(
    expense_id: str,
    db: Session = Depends(get_db),
) -> dict[str, str | bool]:
    """Delete an in-trip expense entry."""
    deleted = delete_expense(db, expense_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Expense {expense_id!r} not found.")
    return {"deleted": True, "expense_id": expense_id}
