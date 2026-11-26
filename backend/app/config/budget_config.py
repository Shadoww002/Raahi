"""Loader and Pydantic schema for pre-trip budget thresholds and labels."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field


class BudgetConfig(BaseModel):
    """Externalized budget calculation defaults and status thresholds."""

    default_buffer_pct: float = Field(default=0.10, ge=0.0, le=0.50)
    max_buffer_pct: float = Field(default=0.30, ge=0.05, le=0.50)
    warn_threshold_pct: float = Field(default=0.85, ge=0.50, le=1.0)
    category_labels: dict[str, str]


def load_budget_config(config_path: Path | None = None) -> BudgetConfig:
    """Load budget configuration from budget_config.json."""
    path = config_path or (Path(__file__).resolve().parent / "budget_config.json")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return BudgetConfig.model_validate(raw)
