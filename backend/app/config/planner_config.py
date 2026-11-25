"""Configuration loader for deterministic itinerary planner constraints."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class PaceLimitConfig(BaseModel):
    day_start_min: int = Field(..., ge=300, le=720)
    day_end_min: int = Field(..., ge=900, le=1439)
    max_attractions: int = Field(..., ge=1, le=8)
    max_active_min: int = Field(..., ge=180, le=900)
    buffer_min: int = Field(..., ge=5, le=60)


class MealWindowConfig(BaseModel):
    lunch_earliest_min: int
    lunch_latest_min: int
    lunch_duration_min: int
    dinner_earliest_min: int
    dinner_latest_min: int
    dinner_duration_min: int


class RoutingConfig(BaseModel):
    road_tortuosity_factor: float = Field(default=1.35, gt=1.0)
    average_speed_kmh: float = Field(default=22.0, gt=5.0)
    min_leg_minutes: int = Field(default=5, ge=1)
    local_transport_inr_per_km: int = Field(default=20, ge=0)


class OptimizationConfig(BaseModel):
    top_attraction_pool: int = Field(default=45, ge=10)
    top_food_pool: int = Field(default=45, ge=10)
    top_stay_pool: int = Field(default=20, ge=5)
    distance_penalty_per_min: float = 0.35
    meal_distance_penalty_per_min: float = 1.5
    best_time_bonus: float = 8.0
    same_subcategory_day_penalty: float = 16.0
    same_subcategory_trip_penalty: float = 6.0
    prominence_tiebreak_weight: float = 0.15
    max_early_wait_min: int = 35
    budget_soft_tolerance: float = 1.15
    nightlife_day_end_min: int = 1335


class PlannerConfig(BaseModel):
    pace_limits: dict[str, PaceLimitConfig]
    meal_windows: MealWindowConfig
    routing: RoutingConfig
    optimization: OptimizationConfig


def load_planner_config(config_path: Path | None = None) -> PlannerConfig:
    """Load and validate planner configuration from JSON."""
    path = config_path or (Path(__file__).resolve().parent / "planner_config.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return PlannerConfig.model_validate(raw)
