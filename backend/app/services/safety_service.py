"""City-agnostic loader for curated safety helplines, area cautions, and scam warnings."""

from __future__ import annotations

import json
from pathlib import Path

from app.config.city_loader import CityConfig, get_repo_root
from app.models.safety import CitySafetyResponse


def load_city_safety(
    city_cfg: CityConfig,
    repo_root: Path | None = None,
) -> CitySafetyResponse:
    """Load and validate city_cfg.curated_safety_json."""
    if not city_cfg.curated_safety_json:
        raise FileNotFoundError(
            f"City {city_cfg.city_id!r} has no curated_safety_json configured."
        )
    path = city_cfg.resolve_path(
        city_cfg.curated_safety_json, repo_root=repo_root or get_repo_root()
    )
    if not path.exists():
        raise FileNotFoundError(f"Curated safety dataset not found at {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return CitySafetyResponse.model_validate(raw)
