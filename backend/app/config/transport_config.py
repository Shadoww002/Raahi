"""Loader and validator for intercity transport scoring weights."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, model_validator


class TransportWeights(BaseModel):
    """Normalized 6-factor weights for ranking transport options (must sum to 1.0)."""

    budget_fit: float = Field(..., ge=0.0, le=1.0)
    comfort_score: float = Field(..., ge=0.0, le=1.0)
    duration_efficiency: float = Field(..., ge=0.0, le=1.0)
    season_weather_fit: float = Field(..., ge=0.0, le=1.0)
    safety_rating: float = Field(..., ge=0.0, le=1.0)
    preference_match: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum(self) -> "TransportWeights":
        total = (
            self.budget_fit
            + self.comfort_score
            + self.duration_efficiency
            + self.season_weather_fit
            + self.safety_rating
            + self.preference_match
        )
        if abs(total - 1.0) > 1e-4:
            raise ValueError(f"Transport weights must sum to 1.0, got {total:.4f}")
        return self


class TransportConfig(BaseModel):
    """Top-level configuration loaded from transport_weights.json."""

    weights: TransportWeights


def load_transport_config(config_path: Path | None = None) -> TransportConfig:
    """Load and validate transport ranking weights from JSON config."""
    path = config_path or (Path(__file__).resolve().parent / "transport_weights.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return TransportConfig.model_validate(raw)
