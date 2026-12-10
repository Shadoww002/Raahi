"""Validated traveler trip profile schemas and NL parsing contracts."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from pydantic import BaseModel, Field, field_validator, model_validator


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
    start_date: str = ""
    end_date: str = ""
    visitor_type: str = "indian"
    adults_count: int | None = Field(default=None, ge=0, le=20)
    children_count: int = Field(default=0, ge=0, le=20)
    seniors_count: int = Field(default=0, ge=0, le=20)
    safety_priority: bool = False
    evening_preference: str = "balanced"
    source_text: str = Field(default="", max_length=1200)
    parser_mode: ParserMode = ParserMode.MANUAL

    @field_validator("traveler_name", "traveler_email", "source_text", "start_date", "end_date")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("visitor_type")
    @classmethod
    def validate_visitor_type(cls, value: str) -> str:
        v = value.strip().lower() or "indian"
        if v not in {"indian", "student", "foreign"}:
            raise ValueError(f"Unsupported visitor_type: {value!r}")
        return v

    @model_validator(mode="after")
    def sync_dates_and_group(self) -> "TripProfileInput":
        if self.adults_count is not None or self.children_count > 0 or self.seniors_count > 0:
            explicit_adults = (
                self.adults_count
                if self.adults_count is not None
                else max(0, self.group_size - self.children_count - self.seniors_count)
            )
            combined = explicit_adults + self.children_count + self.seniors_count
            if combined >= 1:
                self.group_size = min(20, combined)
            if self.children_count > 0:
                self.has_kids = True
            if self.seniors_count > 0:
                self.has_seniors = True
            if (self.has_kids or self.has_seniors) and self.group_size >= 2 and self.group_type == TravelGroupType.SOLO:
                self.group_type = TravelGroupType.FAMILY

        if self.start_date:
            d1 = date.fromisoformat(self.start_date)
            if self.end_date:
                d2 = date.fromisoformat(self.end_date)
                if d2 < d1:
                    raise ValueError("end_date cannot be earlier than start_date")
                self.duration_days = max(1, min(14, (d2 - d1).days + 1))
            if self.season == SeasonPref.ANY:
                m = d1.month
                if m in {12, 1, 2}:
                    self.season = SeasonPref.WINTER
                elif m in {4, 5, 6}:
                    self.season = SeasonPref.SUMMER
                elif m in {7, 8, 9}:
                    self.season = SeasonPref.MONSOON
                else:
                    self.season = SeasonPref.POST_MONSOON
        elif self.end_date:
            date.fromisoformat(self.end_date)

        return self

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
