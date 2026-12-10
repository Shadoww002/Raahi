"""Unified Place model shared across stays, food, attractions, and tips.

Every record tracks provenance (source, verified, last_verified_date, confidence)
and explicitly lists estimated fields so observed facts are never conflated
with planning estimates.
"""

from __future__ import annotations

import json
import re
from datetime import date
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator, model_validator


class PlaceCategory(str, Enum):
    STAY = "stay"
    FOOD = "food"
    ATTRACTION = "attraction"
    TIP = "tip"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class BudgetTier(str, Enum):
    FREE = "free"
    BUDGET = "budget"
    MID = "mid"
    LUXURY = "luxury"
    UNKNOWN = "unknown"


class BestTimeOfDay(str, Enum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"
    NIGHT = "night"
    ANY = "any"


class MobilityAccess(str, Enum):
    EASY = "easy"
    MODERATE_STAIRS = "moderate_stairs"
    STEEP_CLIMB = "steep_climb"
    UNKNOWN = "unknown"


class CrowdLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    UNKNOWN = "unknown"


class IndoorOutdoor(str, Enum):
    INDOOR = "indoor"
    OUTDOOR = "outdoor"
    MIXED = "mixed"


class OsmType(str, Enum):
    NODE = "node"
    WAY = "way"
    RELATION = "relation"
    CURATED = "curated"


PLACE_CSV_COLUMNS: list[str] = [
    "place_id",
    "city",
    "name",
    "name_local",
    "category",
    "subcategory",
    "lat",
    "lon",
    "area",
    "address",
    "vibes",
    "suitable_groups",
    "stay_tier",
    "diet_tags",
    "budget_tier",
    "price_min_inr",
    "price_max_inr",
    "entry_fee_inr",
    "price_is_estimate",
    "opening_hours_osm",
    "typical_open_time",
    "typical_close_time",
    "hours_is_estimate",
    "best_time_of_day",
    "estimated_duration_min",
    "mobility_access",
    "crowd_level",
    "indoor_outdoor",
    "phone",
    "website",
    "wikidata_id",
    "wikimedia_commons",
    "image_attribution",
    "osm_type",
    "osm_id",
    "osm_tags_summary",
    "short_description",
    "estimated_fields",
    "popularity_rank_score",
    "source",
    "verified",
    "last_verified_date",
    "confidence",
    "verification_status",
    "is_must_see",
    "is_evening_experience",
    "is_chain",
    "opening_hours_by_day",
    "closed_weekdays",
    "entry_fee_indian_inr",
    "entry_fee_student_inr",
    "entry_fee_foreign_inr",
    "safety_note",
]

_TIME_RE = re.compile(r"^\d{2}:\d{2}$")


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "yes"}:
        return True
    if text in {"false", "0", "no", ""}:
        return False
    raise ValueError(f"Invalid boolean value: {value!r}")


def _parse_optional_int(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    return int(float(text))


def _parse_pipe_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value).strip()
    if not text:
        return []
    return [part.strip() for part in text.split("|") if part.strip()]


def _parse_int_list(value: Any) -> list[int]:
    if value is None:
        return []
    if isinstance(value, list):
        return [int(v) for v in value]
    text = str(value).strip()
    if not text:
        return []
    return [int(part.strip()) for part in text.split("|") if part.strip().isdigit()]


def _parse_hours_by_day(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items()}
    text = str(value).strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return {str(k): str(v) for k, v in parsed.items()}
    except Exception:
        pass
    return {}


class Place(BaseModel):
    """Unified place entity used across stay, food, attraction, and tip views."""

    place_id: str = Field(..., min_length=3)
    city: str = Field(..., min_length=1, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(..., min_length=1)
    name_local: str = ""
    category: PlaceCategory
    subcategory: str = Field(..., min_length=1)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    area: str = Field(..., min_length=1)
    address: str = ""

    vibes: list[str] = Field(default_factory=list)
    suitable_groups: list[str] = Field(default_factory=list)
    stay_tier: str = ""
    diet_tags: list[str] = Field(default_factory=list)

    budget_tier: BudgetTier = BudgetTier.UNKNOWN
    price_min_inr: int | None = Field(default=None, ge=0)
    price_max_inr: int | None = Field(default=None, ge=0)
    entry_fee_inr: int | None = Field(default=None, ge=0)
    price_is_estimate: bool = True

    opening_hours_osm: str = ""
    typical_open_time: str = ""
    typical_close_time: str = ""
    hours_is_estimate: bool = True
    best_time_of_day: BestTimeOfDay = BestTimeOfDay.ANY
    estimated_duration_min: int = Field(default=0, ge=0, le=720)

    mobility_access: MobilityAccess = MobilityAccess.UNKNOWN
    crowd_level: CrowdLevel = CrowdLevel.UNKNOWN
    indoor_outdoor: IndoorOutdoor = IndoorOutdoor.MIXED

    phone: str = ""
    website: str = ""
    wikidata_id: str = ""
    wikimedia_commons: str = ""
    image_attribution: str = ""

    osm_type: OsmType
    osm_id: int | None = None
    osm_tags_summary: str = "{}"
    short_description: str = ""

    estimated_fields: list[str] = Field(default_factory=list)
    popularity_rank_score: int = Field(default=0, ge=0, le=100)

    source: str = Field(..., min_length=1)
    verified: bool = False
    last_verified_date: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.LOW
    verification_status: str = ""
    is_must_see: bool = False
    is_evening_experience: bool = False
    is_chain: bool = False
    opening_hours_by_day: dict[str, str] = Field(default_factory=dict)
    closed_weekdays: list[int] = Field(default_factory=list)
    entry_fee_indian_inr: int | None = Field(default=None, ge=0)
    entry_fee_student_inr: int | None = Field(default=None, ge=0)
    entry_fee_foreign_inr: int | None = Field(default=None, ge=0)
    safety_note: str = ""

    @field_validator("typical_open_time", "typical_close_time")
    @classmethod
    def validate_time_format(cls, value: str) -> str:
        if value == "":
            return ""
        if not _TIME_RE.match(value):
            raise ValueError(f"Time must be HH:MM or empty, got {value!r}")
        hh, mm = map(int, value.split(":"))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise ValueError(f"Out-of-range HH:MM time: {value!r}")
        return value

    @model_validator(mode="after")
    def validate_invariants(self) -> "Place":
        # Price range consistency
        if (
            self.price_min_inr is not None
            and self.price_max_inr is not None
            and self.price_min_inr > self.price_max_inr
        ):
            raise ValueError(
                f"price_min_inr ({self.price_min_inr}) exceeds price_max_inr ({self.price_max_inr})"
            )

        # Verification provenance rule: unverified records cannot have a verification date,
        # and verified records must record a valid ISO date.
        if self.verified:
            if not self.last_verified_date:
                raise ValueError("verified=True requires a valid last_verified_date (YYYY-MM-DD)")
            date.fromisoformat(self.last_verified_date)
        else:
            if self.last_verified_date != "":
                raise ValueError("verified=False must have an empty last_verified_date")

        # Never disguise missing OSM opening hours as non-estimated unless verified
        if not self.opening_hours_osm and not self.verified and not self.hours_is_estimate:
            raise ValueError(
                "Missing opening_hours_osm on an unverified record requires hours_is_estimate=True"
            )

        # Non-stay records must not carry a stay_tier
        if self.category != PlaceCategory.STAY and self.stay_tier != "":
            raise ValueError("Only category='stay' may define stay_tier")

        # Distinguish verified / estimated / unknown transparently
        if self.verified:
            self.verification_status = "verified"
        elif self.verification_status not in {"verified", "estimated", "unknown"}:
            has_any_concrete = bool(
                self.opening_hours_osm
                or self.entry_fee_inr is not None
                or self.price_min_inr is not None
                or (self.typical_open_time and not self.hours_is_estimate)
            )
            if self.estimated_fields or has_any_concrete or self.typical_open_time:
                self.verification_status = "estimated"
            else:
                self.verification_status = "unknown"

        return self

    def to_csv_row(self) -> dict[str, str]:
        """Serialize this Place to a flat dictionary matching PLACE_CSV_COLUMNS."""
        return {
            "place_id": self.place_id,
            "city": self.city,
            "name": self.name,
            "name_local": self.name_local,
            "category": self.category.value,
            "subcategory": self.subcategory,
            "lat": f"{self.lat:.6f}",
            "lon": f"{self.lon:.6f}",
            "area": self.area,
            "address": self.address,
            "vibes": "|".join(self.vibes),
            "suitable_groups": "|".join(self.suitable_groups),
            "stay_tier": self.stay_tier,
            "diet_tags": "|".join(self.diet_tags),
            "budget_tier": self.budget_tier.value,
            "price_min_inr": "" if self.price_min_inr is None else str(self.price_min_inr),
            "price_max_inr": "" if self.price_max_inr is None else str(self.price_max_inr),
            "entry_fee_inr": "" if self.entry_fee_inr is None else str(self.entry_fee_inr),
            "price_is_estimate": "true" if self.price_is_estimate else "false",
            "opening_hours_osm": self.opening_hours_osm,
            "typical_open_time": self.typical_open_time,
            "typical_close_time": self.typical_close_time,
            "hours_is_estimate": "true" if self.hours_is_estimate else "false",
            "best_time_of_day": self.best_time_of_day.value,
            "estimated_duration_min": str(self.estimated_duration_min),
            "mobility_access": self.mobility_access.value,
            "crowd_level": self.crowd_level.value,
            "indoor_outdoor": self.indoor_outdoor.value,
            "phone": self.phone,
            "website": self.website,
            "wikidata_id": self.wikidata_id,
            "wikimedia_commons": self.wikimedia_commons,
            "image_attribution": self.image_attribution,
            "osm_type": self.osm_type.value,
            "osm_id": "" if self.osm_id is None else str(self.osm_id),
            "osm_tags_summary": self.osm_tags_summary,
            "short_description": self.short_description,
            "estimated_fields": "|".join(self.estimated_fields),
            "popularity_rank_score": str(self.popularity_rank_score),
            "source": self.source,
            "verified": "true" if self.verified else "false",
            "last_verified_date": self.last_verified_date,
            "confidence": self.confidence.value,
            "verification_status": self.verification_status or ("verified" if self.verified else "estimated"),
            "is_must_see": "true" if self.is_must_see else "false",
            "is_evening_experience": "true" if self.is_evening_experience else "false",
            "is_chain": "true" if self.is_chain else "false",
            "opening_hours_by_day": (
                json.dumps(self.opening_hours_by_day, ensure_ascii=False, sort_keys=True)
                if self.opening_hours_by_day
                else ""
            ),
            "closed_weekdays": "|".join(str(d) for d in self.closed_weekdays),
            "entry_fee_indian_inr": "" if self.entry_fee_indian_inr is None else str(self.entry_fee_indian_inr),
            "entry_fee_student_inr": "" if self.entry_fee_student_inr is None else str(self.entry_fee_student_inr),
            "entry_fee_foreign_inr": "" if self.entry_fee_foreign_inr is None else str(self.entry_fee_foreign_inr),
            "safety_note": self.safety_note,
        }

    @classmethod
    def from_csv_row(cls, row: dict[str, str]) -> "Place":
        """Parse a CSV row dictionary into a validated Place model."""
        return cls(
            place_id=row["place_id"].strip(),
            city=row["city"].strip(),
            name=row["name"].strip(),
            name_local=row.get("name_local", "").strip(),
            category=PlaceCategory(row["category"].strip()),
            subcategory=row["subcategory"].strip(),
            lat=float(row["lat"]),
            lon=float(row["lon"]),
            area=row["area"].strip(),
            address=row.get("address", "").strip(),
            vibes=_parse_pipe_list(row.get("vibes", "")),
            suitable_groups=_parse_pipe_list(row.get("suitable_groups", "")),
            stay_tier=row.get("stay_tier", "").strip(),
            diet_tags=_parse_pipe_list(row.get("diet_tags", "")),
            budget_tier=BudgetTier(row.get("budget_tier", "unknown").strip() or "unknown"),
            price_min_inr=_parse_optional_int(row.get("price_min_inr", "")),
            price_max_inr=_parse_optional_int(row.get("price_max_inr", "")),
            entry_fee_inr=_parse_optional_int(row.get("entry_fee_inr", "")),
            price_is_estimate=_parse_bool(row.get("price_is_estimate", "true")),
            opening_hours_osm=row.get("opening_hours_osm", "").strip(),
            typical_open_time=row.get("typical_open_time", "").strip(),
            typical_close_time=row.get("typical_close_time", "").strip(),
            hours_is_estimate=_parse_bool(row.get("hours_is_estimate", "true")),
            best_time_of_day=BestTimeOfDay(
                row.get("best_time_of_day", "any").strip() or "any"
            ),
            estimated_duration_min=int(row.get("estimated_duration_min", "0") or 0),
            mobility_access=MobilityAccess(
                row.get("mobility_access", "unknown").strip() or "unknown"
            ),
            crowd_level=CrowdLevel(row.get("crowd_level", "unknown").strip() or "unknown"),
            indoor_outdoor=IndoorOutdoor(
                row.get("indoor_outdoor", "mixed").strip() or "mixed"
            ),
            phone=row.get("phone", "").strip(),
            website=row.get("website", "").strip(),
            wikidata_id=row.get("wikidata_id", "").strip(),
            wikimedia_commons=row.get("wikimedia_commons", "").strip(),
            image_attribution=row.get("image_attribution", "").strip(),
            osm_type=OsmType(row["osm_type"].strip()),
            osm_id=_parse_optional_int(row.get("osm_id", "")),
            osm_tags_summary=row.get("osm_tags_summary", "{}").strip() or "{}",
            short_description=row.get("short_description", "").strip(),
            estimated_fields=_parse_pipe_list(row.get("estimated_fields", "")),
            popularity_rank_score=int(row.get("popularity_rank_score", "0") or 0),
            source=row["source"].strip(),
            verified=_parse_bool(row.get("verified", "false")),
            last_verified_date=row.get("last_verified_date", "").strip(),
            confidence=ConfidenceLevel(row.get("confidence", "low").strip() or "low"),
            verification_status=row.get("verification_status", "").strip(),
            is_must_see=_parse_bool(row.get("is_must_see", "false")),
            is_evening_experience=_parse_bool(row.get("is_evening_experience", "false")),
            is_chain=_parse_bool(row.get("is_chain", "false")),
            opening_hours_by_day=_parse_hours_by_day(row.get("opening_hours_by_day", "")),
            closed_weekdays=_parse_int_list(row.get("closed_weekdays", "")),
            entry_fee_indian_inr=_parse_optional_int(row.get("entry_fee_indian_inr", "")),
            entry_fee_student_inr=_parse_optional_int(row.get("entry_fee_student_inr", "")),
            entry_fee_foreign_inr=_parse_optional_int(row.get("entry_fee_foreign_inr", "")),
            safety_note=row.get("safety_note", "").strip(),
        )
