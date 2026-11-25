"""City-agnostic CSV loader for unified Place records."""

from __future__ import annotations

import csv
from pathlib import Path

from app.config.city_loader import get_repo_root, load_city_config
from app.models.place import Place


def load_places(city_id: str, repo_root: Path | None = None) -> list[Place]:
    """Load and validate all Place records for the requested city."""
    root = repo_root or get_repo_root()
    city_cfg = load_city_config(city_id, repo_root=root)
    csv_path = city_cfg.resolve_path(city_cfg.places_csv, repo_root=root)
    if not csv_path.exists():
        raise FileNotFoundError(f"Places CSV not found for city '{city_id}': {csv_path}")

    places: list[Place] = []
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            places.append(Place.from_csv_row(row))
    return places
