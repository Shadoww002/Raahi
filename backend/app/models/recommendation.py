"""Response and request models for Raahi's unified recommender."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.config.recommender_config import RecommenderWeights
from app.models.place import Place, PlaceCategory
from app.models.profile import BudgetTierPref, DietPreference, StayTierPref, TripProfileInput


class ScoreFactorContribution(BaseModel):
    """Per-factor score breakdown ensuring explanations reflect real numbers."""

    key: str
    label: str
    raw_score: float = Field(..., ge=0.0, le=1.0)
    weight: float = Field(..., ge=0.0, le=1.0)
    contribution: float = Field(..., ge=0.0, le=100.0)
    detail: str


class ScoredPlace(BaseModel):
    """A Place ranked against a traveler profile with transparent factor attributions."""

    place: Place
    score: float = Field(..., ge=0.0, le=100.0)
    base_score: float = Field(..., ge=0.0, le=100.0)
    demo_penalty_applied: float = Field(default=0.0, ge=0.0)
    distance_km: float = Field(..., ge=0.0)
    factors: list[ScoreFactorContribution]
    why_this: str
    explanation_mode: str = "template"


class RecommendationRequest(BaseModel):
    """Request payload accepting either saved profile_id or inline profile."""

    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    profile_id: str | None = None
    profile: TripProfileInput | None = None
    category: PlaceCategory | None = None
    anchor_place_id: str | None = None
    diet_filter: DietPreference | None = None
    budget_filter: BudgetTierPref | None = None
    stay_tier_filter: StayTierPref | None = None
    demo_mode: bool = False
    limit: int = Field(default=12, ge=1, le=50)


class RecommendationResponse(BaseModel):
    """Ranked Place results along with active profile, anchor, and weights."""

    city_id: str
    category: PlaceCategory | None
    demo_mode: bool
    anchor_name: str
    anchor_lat: float
    anchor_lon: float
    weights_used: RecommenderWeights
    profile_used: TripProfileInput
    total_candidates: int
    results: list[ScoredPlace]
