"""City-agnostic loader for unified Place records (Overpass CSV + optional curated tips JSON)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from app.config.city_loader import get_repo_root, load_city_config
from app.models.place import (
    BestTimeOfDay,
    BudgetTier,
    ConfidenceLevel,
    CrowdLevel,
    IndoorOutdoor,
    MobilityAccess,
    OsmType,
    Place,
    PlaceCategory,
)


def _load_curated_tips(city_id: str, tips_path: Path) -> list[Place]:
    """Load owner-editable curated tips JSON into unified Place(category='tip') records."""
    if not tips_path.exists():
        return []
    payload = json.loads(tips_path.read_text(encoding="utf-8"))
    tips: list[Place] = []
    for item in payload.get("tips", []):
        tips.append(
            Place(
                place_id=item["place_id"],
                city=city_id,
                name=item["name"],
                name_local=item.get("name_local", ""),
                category=PlaceCategory.TIP,
                subcategory=item["subcategory"],
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                area=item["area"],
                address="",
                vibes=item.get("vibes", ["heritage"]),
                suitable_groups=item.get("suitable_groups", ["solo", "couple", "family", "group"]),
                stay_tier="",
                diet_tags=[],
                budget_tier=BudgetTier(item.get("budget_tier", "free")),
                price_min_inr=None,
                price_max_inr=None,
                entry_fee_inr=0 if item.get("budget_tier", "free") == "free" else None,
                price_is_estimate=item.get("budget_tier", "free") != "free",
                opening_hours_osm="",
                typical_open_time="",
                typical_close_time="",
                hours_is_estimate=True,
                best_time_of_day=BestTimeOfDay(item.get("best_time_of_day", "any")),
                estimated_duration_min=0,
                mobility_access=MobilityAccess(item.get("mobility_access", "easy")),
                crowd_level=CrowdLevel(item.get("crowd_level", "medium")),
                indoor_outdoor=IndoorOutdoor(item.get("indoor_outdoor", "mixed")),
                osm_type=OsmType.CURATED,
                osm_id=None,
                osm_tags_summary="{}",
                short_description=item["short_description"],
                estimated_fields=[],
                popularity_rank_score=int(item.get("popularity_rank_score", 70)),
                source=item.get("source", "curated:raahi"),
                verified=bool(item.get("verified", False)),
                last_verified_date=item.get("last_verified_date", ""),
                confidence=ConfidenceLevel(item.get("confidence", "medium")),
            )
        )
    return tips


def _load_media_bundle(city_cfg, repo_root: Path) -> dict[str, dict]:
    """Load optional city Wikimedia Commons media lookup tables (empty if absent)."""
    rel_path = getattr(city_cfg, "curated_media_json", "")
    if not rel_path:
        return {}
    media_path = city_cfg.resolve_path(rel_path, repo_root=repo_root)
    if not media_path.exists():
        return {}
    try:
        data = json.loads(media_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _resolve_place_media(place: Place, media_bundle: dict[str, dict]) -> Place:
    """Attach Wikimedia Commons URL + attribution when a Place has none."""
    if place.wikimedia_commons.startswith("https://"):
        return place
    if not media_bundle:
        return place

    by_place = media_bundle.get("by_place_id", {})
    by_qid = media_bundle.get("by_wikidata_id", {})
    by_subcat = media_bundle.get("by_subcategory", {})

    record = None
    if isinstance(by_place, dict):
        record = by_place.get(place.place_id)
    if not record and place.wikidata_id and isinstance(by_qid, dict):
        record = by_qid.get(place.wikidata_id)
    if not record and isinstance(by_subcat, dict):
        pool = (
            by_subcat.get(place.subcategory)
            or by_subcat.get(place.category.value)
            or by_subcat.get("tip")
        )
        if isinstance(pool, list) and pool:
            idx = sum((i + 1) * ord(ch) for i, ch in enumerate(place.place_id)) % len(pool)
            record = pool[idx]

    if isinstance(record, dict) and str(record.get("thumb_url", "")).startswith("https://"):
        return place.model_copy(
            update={
                "wikimedia_commons": str(record["thumb_url"]),
                "image_attribution": str(
                    record.get("attribution", "Wikimedia Commons (license-verified)")
                ),
            }
        )
    return place


def load_places(city_id: str, repo_root: Path | None = None) -> list[Place]:
    """Load and validate all Place records (CSV + optional curated tips) for a city."""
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

    if city_cfg.curated_tips_json:
        tips_path = city_cfg.resolve_path(city_cfg.curated_tips_json, repo_root=root)
        places.extend(_load_curated_tips(city_id, tips_path))

    media_bundle = _load_media_bundle(city_cfg, root)
    if media_bundle:
        places = [_resolve_place_media(place, media_bundle) for place in places]

    return places
