"""Pydantic contracts for deterministic day-by-day itineraries and constraint validation."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field

from app.models.place import Place
from app.models.profile import TripPace, TripProfileInput


class StopRole(str, Enum):
    STAY_START = "stay_start"
    ATTRACTION = "attraction"
    LUNCH = "lunch"
    DINNER = "dinner"
    STAY_END = "stay_end"


class ScheduledStop(BaseModel):
    """A single time-windowed stop inside a day's itinerary."""

    order_index: int = Field(..., ge=0)
    role: StopRole
    place: Place
    arrival_min: int = Field(..., ge=0, le=1439)
    departure_min: int = Field(..., ge=0, le=1439)
    arrival_time: str
    departure_time: str
    duration_min: int = Field(..., ge=0)
    open_min: int = Field(..., ge=0, le=1439)
    close_min: int = Field(..., ge=0, le=1439)
    estimated_cost_inr: int = Field(default=0, ge=0)
    cost_is_estimate: bool = True
    score: float = Field(default=0.0, ge=0.0, le=100.0)
    why_this: str = ""
    locked: bool = False
    status: str = "pending"
    safety_alert: str = ""
    closed_warning: str = ""


class RouteLeg(BaseModel):
    """Directed travel segment between consecutive stops (reused by M4 animated map)."""

    from_place_id: str
    to_place_id: str
    from_name: str
    to_name: str
    distance_km: float = Field(..., ge=0.0)
    travel_min: int = Field(..., ge=0)
    travel_source: str = "haversine_estimate"
    travel_is_estimate: bool = True
    geometry_coords: list[list[float]] = Field(default_factory=list)


class PlanDay(BaseModel):
    """One feasible day of sightseeing, meals, transit legs, and curated tips."""

    day_number: int = Field(..., ge=1)
    date_iso: str = ""
    weekday_label: str = ""
    title: str
    zone_focus: str
    stops: list[ScheduledStop]
    legs: list[RouteLeg]
    tips: list[Place] = Field(default_factory=list)
    alternatives: list[Place] = Field(default_factory=list)
    attractions_count: int = Field(..., ge=0)
    active_minutes: int = Field(..., ge=0)
    total_distance_km: float = Field(..., ge=0.0)
    total_travel_min: int = Field(..., ge=0)
    stay_cost_inr: int = Field(default=0, ge=0)
    food_cost_inr: int = Field(default=0, ge=0)
    entry_cost_inr: int = Field(default=0, ge=0)
    transport_cost_inr: int = Field(default=0, ge=0)
    estimated_total_inr: int = Field(default=0, ge=0)


class PlanValidationResult(BaseModel):
    """Output of the independent 10-constraint plan validator."""

    passed: bool
    checks_run: list[str]
    violations: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TripPlan(BaseModel):
    """Complete multi-day deterministic Jaipur itinerary."""

    plan_id: str = ""
    city_id: str
    profile_id: str | None = None
    profile_used: TripProfileInput
    base_stay: Place
    stay_nightly_inr: int = Field(..., ge=0)
    stay_why_this: str = ""
    days: list[PlanDay]
    total_estimated_cost_inr: int = Field(..., ge=0)
    total_distance_km: float = Field(..., ge=0.0)
    demo_mode: bool = False
    routing_mode: str = "haversine_estimate"
    local_search_swaps_applied: int = 0
    validation: PlanValidationResult
    version: int = 1
    can_undo: bool = False
    share_token: str | None = None
    is_read_only: bool = False
    quality_notes: list[str] = Field(default_factory=list)
    created_at: datetime | None = None


class ShareLinkResponse(BaseModel):
    """Read-only share token response."""

    plan_id: str
    share_token: str
    read_only: bool = True


class GeneratePlanRequest(BaseModel):
    """Request payload to generate and persist a deterministic itinerary."""

    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    profile_id: str | None = None
    profile: TripProfileInput | None = None
    demo_mode: bool = False
    use_osrm: bool = False
    save: bool = True


class SwapStopRequest(BaseModel):
    """Replace an attraction stop in an existing saved plan and re-validate."""

    day_number: int = Field(..., ge=1)
    old_place_id: str
    new_place_id: str


class CorridorFoodStop(BaseModel):
    """Popular food stop located near a planned day's route corridor."""

    place: Place
    corridor_distance_km: float = Field(..., ge=0.0)
    route_progress: float = Field(..., ge=0.0, le=1.0)
    near_leg_index: int = Field(..., ge=0)
    score: float = Field(..., ge=0.0, le=100.0)
    why_this: str


class PlanMapData(BaseModel):
    """Full itinerary paired with per-day corridor food stops for the animated route map."""

    plan: TripPlan
    corridor_food_by_day: dict[int, list[CorridorFoodStop]]


class ReplanReason(str, Enum):
    CLOSED = "closed"
    RAIN = "rain"
    LATE = "late"


class ReplanRequest(BaseModel):
    """Dynamic disruption repair payload for an existing TripPlan."""

    day_number: int = Field(..., ge=1, le=14)
    reason: ReplanReason
    closed_place_id: str | None = None
    delay_minutes: int = Field(default=90, ge=15, le=360)


class ReplanResponse(BaseModel):
    """Repaired, re-validated TripPlan plus a clear human summary of what changed."""

    plan: TripPlan
    reason: ReplanReason
    day_number: int
    changes_made: list[str]
    dropped_place_names: list[str] = Field(default_factory=list)
    added_place_names: list[str] = Field(default_factory=list)
    new_start_time: str


class PlanEditAction(str, Enum):
    ADD_STOP = "add_stop"
    REMOVE_STOP = "remove_stop"
    REPLACE_STOP = "replace_stop"
    MOVE_STOP = "move_stop"
    REORDER_STOPS = "reorder_stops"
    UPDATE_DURATION = "update_duration"
    LOCK_STOP = "lock_stop"
    UNLOCK_STOP = "unlock_stop"
    REGENERATE_UNLOCKED = "regenerate_unlocked"
    UPDATE_PREFERENCES = "update_preferences"
    SET_STOP_STATUS = "set_stop_status"


class PlanEditRequest(BaseModel):
    """User-driven incremental modification request against a persisted TripPlan."""

    action: PlanEditAction
    day_number: int = Field(default=1, ge=1, le=14)
    target_day_number: int | None = Field(default=None, ge=1, le=14)
    place_id: str | None = None
    replacement_place_id: str | None = None
    ordered_place_ids: list[str] | None = None
    duration_min: int | None = Field(default=None, ge=15, le=360)
    pace: TripPace | None = None
    daily_budget_inr: int | None = Field(default=None, ge=500, le=1_000_000)
    status: str | None = Field(default=None, pattern=r"^(pending|arrived|skipped)$")
    preview: bool = False


class PlanChangeDiff(BaseModel):
    """Preview summary showing exact itinerary diffs before committing modifications."""

    candidate_plan: TripPlan
    changes_summary: list[str] = Field(default_factory=list)
    added_place_names: list[str] = Field(default_factory=list)
    removed_place_names: list[str] = Field(default_factory=list)
    preserved_locked_names: list[str] = Field(default_factory=list)
    travel_time_delta_min: int = 0
    cost_delta_inr: int = 0
    applied: bool = False
    edit_request: PlanEditRequest | None = None


class ChatEditRequest(BaseModel):
    """Natural-language request to apply validated edits to a saved TripPlan."""

    message: str = Field(..., min_length=3, max_length=600)
    active_day_number: int = Field(default=1, ge=1, le=14)
    preview_only: bool = False


class ChatEditResponse(BaseModel):
    """Validated conversational edit outcome plus explanation."""

    plan: TripPlan
    assistant_summary: str
    operations_applied: list[str] = Field(default_factory=list)
    used_llm: bool = False
    pending_confirmation: bool = False
    preview_diff: PlanChangeDiff | None = None


class IntercityTransitLeg(BaseModel):
    """Curated transit connection between two consecutive Rajasthan circuit cities."""

    from_city_id: str
    to_city_id: str
    from_city_name: str
    to_city_name: str
    mode: str
    recommended_title: str
    duration_hours: float
    estimated_cost_inr: int
    cost_is_estimate: bool = True
    notes: str = ""
    booking_link: str = ""


class MultiCityCircuitRequest(BaseModel):
    """Request to build a coordinated multi-city Rajasthan trip circuit."""

    city_ids: list[str] = Field(..., min_length=2, max_length=5)
    total_days: int = Field(default=6, ge=2, le=14)
    days_per_city: list[int] | None = None
    profile: TripProfileInput | None = None
    demo_mode: bool = False
    use_osrm: bool = False
    save_legs: bool = False


class MultiCityCircuitResponse(BaseModel):
    """Coordinated multi-city Rajasthan itinerary with intercity transit & combined budget."""

    circuit_title: str
    total_days: int
    city_ids: list[str]
    city_plans: list[TripPlan]
    intercity_legs: list[IntercityTransitLeg]
    total_local_cost_inr: int
    total_intercity_cost_inr: int
    total_estimated_cost_inr: int
    all_validations_passed: bool
