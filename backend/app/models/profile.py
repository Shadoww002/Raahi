"""Validated traveler trip profile schemas and NL parsing contracts."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator


class TravelGroupType(str, Enum):
    SOLO = "solo"
    COUPLE = "couple"
    FAMILY = "family"
    GROUP = "group"


class BudgetTierPref(str, Enum):
    BUDGET = "budget"
    MID = "mid"
    LUXURY = "luxury"


class TripPace(str, Enum):
    RELAXED = "relaxed"
    MODERATE = "moderate"
    PACKED = "packed"


class MobilityNeed(str, Enum):
    ACCESSIBLE = "accessible"
    MODERATE = "moderate"
    ACTIVE = "active"


class DietPreference(str, Enum):
    ANY = "any"
    VEG = "veg"
    VEGAN = "vegan"
    JAIN = "jain"
    NON_VEG = "non_veg"


class StayTierPref(str, Enum):
    HOSTEL = "hostel"
    BUDGET = "budget"
    MID = "mid"
    HERITAGE_HAVELI = "heritage_haveli"
    LUXURY = "luxury"


class SeasonPref(str, Enum):
    ANY = "any"
    WINTER = "winter"
    SUMMER = "summer"
    MONSOON = "monsoon"
    POST_MONSOON = "post_monsoon"


class VibeTag(str, Enum):
    HERITAGE = "heritage"
    SPIRITUAL = "spiritual"
    FOOD = "food"
    SHOPPING = "shopping"
    NATURE = "nature"
    NIGHTLIFE = "nightlife"
    PHOTOGRAPHY = "photography"
    ART_CULTURE = "art_culture"


class ParserMode(str, Enum):
    MANUAL = "manual"
    RULE_BASED = "rule_based"
    LLM = "llm"


class TripProfileInput(BaseModel):
    """Validated user preference profile used across Recommender (M2) and Planner (M3)."""

    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")
    traveler_name: str = Field(default="", max_length=80)
    traveler_email: str = Field(default="", max_length=160)
    duration_days: int = Field(default=3, ge=1, le=14)
    group_type: TravelGroupType = TravelGroupType.COUPLE
    group_size: int = Field(default=2, ge=1, le=20)
    has_seniors: bool = False
    has_kids: bool = False
    budget_tier: BudgetTierPref = BudgetTierPref.MID
    total_budget_inr: int | None = Field(default=None, ge=500, le=5_000_000)
    daily_budget_inr: int = Field(default=7000, ge=500, le=1_000_000)
    vibes: list[VibeTag] = Field(
        default_factory=lambda: [VibeTag.HERITAGE, VibeTag.FOOD],
        min_length=1,
    )
    pace: TripPace = TripPace.MODERATE
    mobility: MobilityNeed = MobilityNeed.MODERATE
    diet: DietPreference = DietPreference.ANY
    stay_tier: StayTierPref = StayTierPref.MID
    season: SeasonPref = SeasonPref.ANY
    source_text: str = Field(default="", max_length=1200)
    parser_mode: ParserMode = ParserMode.MANUAL

    @field_validator("traveler_name", "traveler_email", "source_text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("vibes")
    @classmethod
    def deduplicate_vibes(cls, value: list[VibeTag]) -> list[VibeTag]:
        deduped = list(dict.fromkeys(value))
        if not deduped:
            raise ValueError("Select at least one travel vibe.")
        return deduped


class SavedTripProfile(TripProfileInput):
    """Persisted traveler trip profile returned by the API."""

    profile_id: str
    created_at: datetime
    updated_at: datetime


class NLParseRequest(BaseModel):
    """Input payload for natural-language preference parsing."""

    text: str = Field(..., min_length=3, max_length=1200)
    city_id: str = Field(default="jaipur", min_length=1, pattern=r"^[a-z0-9_-]+$")


class NLParseResponse(BaseModel):
    """Structured profile plus extraction transparency metadata."""

    profile: TripProfileInput
    parser_mode: ParserMode
    matched_fields: list[str]
    defaulted_fields: list[str]
    parse_confidence: float = Field(..., ge=0.0, le=1.0)
    notes: list[str] = Field(default_factory=list)
