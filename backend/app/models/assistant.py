"""Pydantic contracts for context-aware In-Trip AI Travel Assistant and Saved Places."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.models.place import Place
from app.models.plan import PlanEditRequest, ReplanRequest


class AssistantActionSuggestion(BaseModel):
    """Proposed UI/planner action paired with an explicit confirmation flag."""

    action_type: Literal[
        "add_stop",
        "replace_stop",
        "replan",
        "edit_pace",
        "view_map",
        "open_budget",
        "save_place",
        "none",
    ] = "none"
    label: str
    day_number: int = Field(default=1, ge=1, le=14)
    place_id: str | None = None
    requires_confirmation: bool = False
    edit_payload: PlanEditRequest | None = None
    replan_payload: ReplanRequest | None = None


class AssistantSuggestedPlace(BaseModel):
    """Contextual nearby/free-time place pick excluding already-planned itinerary stops."""

    place: Place
    distance_km: float = Field(..., ge=0.0)
    travel_min: int = Field(..., ge=0)
    reason: str
    already_in_itinerary: bool = False


class AssistantHistoryTurn(BaseModel):
    """Minimal prior conversation turn scoped to the active trip."""

    role: Literal["user", "assistant"]
    text: str = Field(..., max_length=600)


class AssistantQueryRequest(BaseModel):
    """Scoped request to the context-aware In-Trip AI Travel Assistant."""

    plan_id: str | None = None
    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    day_number: int = Field(default=1, ge=1, le=14)
    message: str = Field(..., min_length=2, max_length=600)
    user_lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    user_lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    free_minutes: int | None = Field(default=None, ge=15, le=720)
    history: list[AssistantHistoryTurn] = Field(default_factory=list, max_length=12)
    excluded_place_ids: list[str] = Field(default_factory=list, max_length=60)


class AssistantQueryResponse(BaseModel):
    """Grounded answer, suggested stops, and confirmable actions."""

    answer: str
    intent: str
    used_llm: bool = False
    context_used: list[str] = Field(default_factory=list)
    missing_context: list[str] = Field(default_factory=list)
    suggested_places: list[AssistantSuggestedPlace] = Field(default_factory=list)
    proposed_actions: list[AssistantActionSuggestion] = Field(default_factory=list)
    follow_up_prompts: list[str] = Field(default_factory=list)


class SavedPlaceCreateRequest(BaseModel):
    """Request to bookmark a Place into the traveler's owner-scoped saved list."""

    place_id: str = Field(..., min_length=3, max_length=128)
    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    note: str = Field(default="", max_length=240)


class SavedPlaceItem(BaseModel):
    """Owner-scoped saved bookmark hydrated with unified Place metadata."""

    id: str
    city_id: str
    place_id: str
    note: str = ""
    created_at: str
    place: Place
