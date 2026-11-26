"""Pydantic schemas for pre-trip budget estimates and planned-vs-actual expense tracking."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class BudgetCategory(str, Enum):
    STAY = "stay"
    FOOD = "food"
    TRANSPORT = "transport"
    ENTRY = "entry"
    BUFFER = "buffer"


class BudgetStatus(str, Enum):
    ON_TRACK = "on_track"
    NEAR_LIMIT = "near_limit"
    OVER_BUDGET = "over_budget"


class ExpenseCreateRequest(BaseModel):
    """Validated payload to record an in-trip expense against a TripPlan."""

    plan_id: str = Field(..., min_length=1, max_length=64)
    day_number: int = Field(default=1, ge=1, le=14)
    category: BudgetCategory
    title: str = Field(..., min_length=1, max_length=120)
    amount_inr: int = Field(..., ge=0, le=5_000_000)
    note: str = Field(default="", max_length=300)

    @field_validator("title", "note")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class ExpenseItem(BaseModel):
    """Persisted expense record returned by API endpoints."""

    expense_id: str
    plan_id: str
    day_number: int = Field(..., ge=1, le=14)
    category: BudgetCategory
    title: str
    amount_inr: int = Field(..., ge=0)
    note: str = ""
    created_at: datetime


class CategoryBudgetComparison(BaseModel):
    """Planned vs actual spend summary for one budget category."""

    category: BudgetCategory
    label: str
    planned_inr: int = Field(..., ge=0)
    actual_inr: int = Field(..., ge=0)
    variance_inr: int
    utilization_pct: float = Field(..., ge=0.0)
    status: BudgetStatus
    is_estimate: bool = True


class DayBudgetComparison(BaseModel):
    """Planned vs actual local spend summary for a single itinerary day."""

    day_number: int = Field(..., ge=1)
    title: str
    planned_inr: int = Field(..., ge=0)
    actual_inr: int = Field(..., ge=0)
    variance_inr: int


class IntercityTransportSelection(BaseModel):
    """Optional M5 round-trip intercity transport included in the budget summary."""

    origin_id: str
    origin_name: str
    option_id: str
    title: str
    round_trip_group_inr: int = Field(..., ge=0)


class BudgetSummaryResponse(BaseModel):
    """Complete pre-trip estimate + planned-vs-actual variance dashboard payload."""

    plan_id: str
    city_id: str
    duration_days: int = Field(..., ge=1)
    group_size: int = Field(..., ge=1)
    trip_budget_cap_inr: int = Field(..., ge=0)
    buffer_pct: float = Field(..., ge=0.0, le=0.50)
    local_planned_inr: int = Field(..., ge=0)
    intercity_transport_inr: int = Field(..., ge=0)
    buffer_planned_inr: int = Field(..., ge=0)
    total_planned_inr: int = Field(..., ge=0)
    total_actual_inr: int = Field(..., ge=0)
    remaining_inr: int
    utilization_pct: float = Field(..., ge=0.0)
    overall_status: BudgetStatus
    cap_headroom_inr: int
    intercity_selection: IntercityTransportSelection | None = None
    categories: list[CategoryBudgetComparison]
    days: list[DayBudgetComparison]
    expenses: list[ExpenseItem]
    alerts: list[str] = Field(default_factory=list)
