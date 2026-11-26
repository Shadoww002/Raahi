"""Pydantic contracts for curated safety helplines, area cautions, and scam warnings."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.place import ConfidenceLevel


class EmergencyNumber(BaseModel):
    """Curated emergency phone helpline with explicit verification provenance."""

    id: str
    label: str
    number: str
    description: str
    availability: str = "24x7"
    source: str = "curated:raahi"
    verified: bool = False
    last_verified_date: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.HIGH


class AreaCaution(BaseModel):
    """Neighborhood-level safety and timing guidance aligned with city zones."""

    id: str
    area: str
    severity: str = Field(..., pattern=r"^(low|moderate|high)$")
    best_hours_note: str
    summary: str
    advice: str
    source: str = "curated:raahi"
    verified: bool = False
    last_verified_date: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class ScamWarning(BaseModel):
    """Common tourist scam description and prevention steps."""

    id: str
    title: str
    risk_level: str = Field(..., pattern=r"^(low|moderate|high)$")
    where_common: str
    how_it_works: str
    how_to_avoid: str
    source: str = "curated:raahi"
    verified: bool = False
    last_verified_date: str = ""
    confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM


class CitySafetyResponse(BaseModel):
    """Full curated safety guidance payload for a destination city."""

    city_id: str
    meta: dict[str, str] = Field(default_factory=dict)
    emergency_numbers: list[EmergencyNumber] = Field(default_factory=list)
    area_cautions: list[AreaCaution] = Field(default_factory=list)
    scam_warnings: list[ScamWarning] = Field(default_factory=list)
