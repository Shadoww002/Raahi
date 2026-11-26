"""Pydantic contracts for city-agnostic intercity transport ranking and deep links."""

from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field

from app.config.transport_config import TransportWeights
from app.models.place import ConfidenceLevel
from app.models.profile import BudgetTierPref, TripProfileInput
from app.models.recommendation import ScoreFactorContribution


class TransportMode(str, Enum):
    TRAIN = "train"
    FLIGHT = "flight"
    BUS = "bus"
    CAR = "car"


class PreferredTransportMode(str, Enum):
    ANY = "any"
    TRAIN = "train"
    FLIGHT = "flight"
    BUS = "bus"
    CAR = "car"


class TransportSubMode(str, Enum):
    TRAIN_EXPRESS = "train_express"
    TRAIN_BUDGET = "train_budget"
    BUS_AC = "bus_ac"
    CAR_HIGHWAY = "car_highway"
    FLIGHT = "flight"


class PricingUnit(str, Enum):
    PER_PERSON = "per_person"
    PER_VEHICLE = "per_vehicle"


class ArrivalHub(BaseModel):
    """Destination transit gateway (rail station, airport, or bus terminal)."""

    hub_id: str
    name: str
    mode: TransportMode
    area: str
    distance_to_center_km: float = Field(..., ge=0.0)
    last_mile_note: str


class CuratedTransportOption(BaseModel):
    """Owner-editable intercity transport option with explicit provenance & estimates."""

    option_id: str
    mode: TransportMode
    sub_mode: TransportSubMode
    title: str
    operator_hint: str
    budget_tier: BudgetTierPref
    pricing_unit: PricingUnit
    price_min_inr: int = Field(..., ge=0)
    price_max_inr: int = Field(..., ge=0)
    duration_hours: float = Field(..., gt=0.0)
    door_to_door_hours: float = Field(..., gt=0.0)
    comfort_rating: float = Field(..., ge=1.0, le=5.0)
    safety_rating: float = Field(..., ge=1.0, le=5.0)
    season_scores: dict[str, float]
    season_note: str = ""
    booking_label: str
    deep_link: str
    secondary_label: str = ""
    secondary_link: str = ""
    source: str = "curated:raahi"
    verified: bool = False
    last_verified_date: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class TransportOriginData(BaseModel):
    """One intercity corridor leading into the destination city."""

    origin_id: str
    origin_name: str
    distance_km: float = Field(..., gt=0.0)
    options: list[CuratedTransportOption] = Field(default_factory=list)


class CityTransportCatalog(BaseModel):
    """Full curated transport JSON loaded from city_cfg.curated_transport_json."""

    city_id: str
    meta: dict[str, str] = Field(default_factory=dict)
    arrival_hubs: list[ArrivalHub] = Field(default_factory=list)
    origins: list[TransportOriginData] = Field(default_factory=list)


class TransportOriginSummary(BaseModel):
    """Lightweight origin summary for UI dropdowns and origin selectors."""

    origin_id: str
    origin_name: str
    distance_km: float = Field(..., gt=0.0)
    option_count: int = Field(..., ge=0)
    modes: list[TransportMode] = Field(default_factory=list)


class TransportOriginsResponse(BaseModel):
    """Available curated origins and arrival gateways for a destination city."""

    city_id: str
    last_curated: str = ""
    arrival_hubs: list[ArrivalHub] = Field(default_factory=list)
    origins: list[TransportOriginSummary] = Field(default_factory=list)


class ScoredTransportOption(BaseModel):
    """Transport option ranked against a traveler profile with transparent factor math."""

    option: CuratedTransportOption
    score: float = Field(..., ge=0.0, le=100.0)
    estimated_one_way_group_inr: int = Field(..., ge=0)
    estimated_one_way_per_person_inr: int = Field(..., ge=0)
    estimated_round_trip_group_inr: int = Field(..., ge=0)
    is_estimate: bool = True
    factors: list[ScoreFactorContribution]
    why_this: str
    arrival_hub: ArrivalHub | None = None


class TransportRankRequest(BaseModel):
    """Request body for personalized intercity transport ranking."""

    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    origin_id: str = Field(default="delhi", min_length=1, pattern=r"^[a-z0-9_-]+$")
    profile_id: str | None = None
    profile: TripProfileInput | None = None
    preferred_mode: PreferredTransportMode = PreferredTransportMode.ANY
    weights_override: TransportWeights | None = None


class TransportRankResponse(BaseModel):
    """Ranked transport options along with active profile, weights, and gateway info."""

    city_id: str
    origin_id: str
    origin_name: str
    distance_km: float
    preferred_mode: PreferredTransportMode
    profile_used: TripProfileInput
    weights_used: TransportWeights
    arrival_hubs: list[ArrivalHub] = Field(default_factory=list)
    last_curated: str = ""
    results: list[ScoredTransportOption]
