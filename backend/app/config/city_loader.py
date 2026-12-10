"""City-agnostic configuration loader.

Adding a new city requires only a new JSON manifest under data/cities/<city_id>.json
and its corresponding data files; no Python code changes are needed.
"""

from __future__ import annotations

import json
from pathlib import Path
from pydantic import BaseModel, Field, model_validator


def get_repo_root() -> Path:
    """Return the repository root directory relative to this file."""
    return Path(__file__).resolve().parents[3]


class Coordinates(BaseModel):
    """WGS84 latitude and longitude pair."""

    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)


class CityBBox(BaseModel):
    """Geographic bounding box for Overpass queries and coordinate validation."""

    south: float = Field(..., ge=-90.0, le=90.0)
    west: float = Field(..., ge=-180.0, le=180.0)
    north: float = Field(..., ge=-90.0, le=90.0)
    east: float = Field(..., ge=-180.0, le=180.0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "CityBBox":
        if self.south >= self.north:
            raise ValueError("bbox.south must be strictly less than bbox.north")
        if self.west >= self.east:
            raise ValueError("bbox.west must be strictly less than bbox.east")
        return self

    def contains(self, lat: float, lon: float) -> bool:
        """Return True if (lat, lon) lies inside the bounding box."""
        return self.south <= lat <= self.north and self.west <= lon <= self.east

    def to_overpass_str(self) -> str:
        """Format bounding box in Overpass QL order: (south,west,north,east)."""
        return f"{self.south},{self.west},{self.north},{self.east}"


class ZoneConfig(BaseModel):
    """Named neighborhood/zone anchor used to assign areas to OSM points."""

    name: str = Field(..., min_length=1)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    radius_km: float = Field(..., gt=0.0)
    aliases: list[str] = Field(default_factory=list)
    vibe_note: str = ""


class CityConfig(BaseModel):
    """Full manifest for a supported city."""

    city_id: str = Field(..., min_length=1, pattern=r"^[a-z0-9_-]+$")
    display_name: str = Field(..., min_length=1)
    tagline: str = ""
    state: str = ""
    country: str = Field(..., min_length=1)
    currency: str = "INR"
    center: Coordinates
    bbox: CityBBox
    places_csv: str = Field(..., min_length=1)
    raw_overpass_json: str = Field(..., min_length=1)
    verify_md: str = Field(..., min_length=1)
    curated_tips_json: str = ""
    curated_transport_json: str = ""
    curated_safety_json: str = ""
    curated_media_json: str = ""
    curated_landmarks_json: str = ""
    default_area: str = "City Center"
    min_places_threshold: int = Field(default=150, ge=1)
    zones: list[ZoneConfig] = Field(default_factory=list)

    def resolve_path(self, relative_path: str, repo_root: Path | None = None) -> Path:
        """Resolve a manifest-relative path against the repository root."""
        root = repo_root or get_repo_root()
        return (root / relative_path).resolve()


_CITY_DISPLAY_ORDER = ["jaipur", "udaipur", "jodhpur", "jaisalmer", "pushkar"]


def list_city_ids(repo_root: Path | None = None) -> list[str]:
    """Return configured city IDs under data/cities/ with flagship destinations ordered first."""
    root = repo_root or get_repo_root()
    cities_dir = root / "data" / "cities"
    if not cities_dir.exists():
        return []
    found = {p.stem for p in cities_dir.glob("*.json")}
    ordered = [cid for cid in _CITY_DISPLAY_ORDER if cid in found]
    remaining = sorted(cid for cid in found if cid not in _CITY_DISPLAY_ORDER)
    return ordered + remaining


def load_city_config(city_id: str, repo_root: Path | None = None) -> CityConfig:
    """Load and validate data/cities/<city_id>.json."""
    root = repo_root or get_repo_root()
    manifest_path = root / "data" / "cities" / f"{city_id}.json"
    if not manifest_path.exists():
        available = ", ".join(list_city_ids(root)) or "none"
        raise FileNotFoundError(
            f"City manifest not found: {manifest_path}. Available cities: {available}"
        )
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    return CityConfig.model_validate(raw)
