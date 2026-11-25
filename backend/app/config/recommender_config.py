"""Loader and validator for recommender scoring weights configuration."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field, model_validator


class RecommenderWeights(BaseModel):
    """Normalized scoring factor weights (must sum to 1.0)."""

    vibe_match: float = Field(..., ge=0.0, le=1.0)
    budget_fit: float = Field(..., ge=0.0, le=1.0)
    group_and_mobility: float = Field(..., ge=0.0, le=1.0)
    diet_and_style: float = Field(..., ge=0.0, le=1.0)
    location_proximity: float = Field(..., ge=0.0, le=1.0)
    prominence_richness: float = Field(..., ge=0.0, le=1.0)
    data_trust: float = Field(..., ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum(self) -> "RecommenderWeights":
        total = (
            self.vibe_match
            + self.budget_fit
            + self.group_and_mobility
            + self.diet_and_style
            + self.location_proximity
            + self.prominence_richness
            + self.data_trust
        )
        if abs(total - 1.0) > 1e-4:
            raise ValueError(f"Recommender weights must sum to 1.0, got {total:.4f}")
        return self


class RecommenderConfig(BaseModel):
    """Top-level configuration loaded from recommender_weights.json."""

    weights: RecommenderWeights
    distance_scale_km: float = Field(default=5.0, gt=0.0)
    demo_unverified_penalty: float = Field(default=12.0, ge=0.0, le=50.0)


def load_recommender_config(config_path: Path | None = None) -> RecommenderConfig:
    """Load and validate recommender scoring weights from JSON config."""
    path = config_path or (Path(__file__).resolve().parent / "recommender_weights.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return RecommenderConfig.model_validate(raw)
