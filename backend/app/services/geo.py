"""Geographic helpers: Haversine great-circle distance and zone assignment."""

from __future__ import annotations

import math
from app.config.city_loader import CityConfig

EARTH_RADIUS_METERS = 6_371_000.0


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    # Clamp numeric edge case slightly above 1.0 from floating-point rounding
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_METERS * c


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers."""
    return haversine_meters(lat1, lon1, lat2, lon2) / 1000.0


def assign_zone(
    lat: float,
    lon: float,
    osm_tags: dict[str, str],
    city_config: CityConfig,
) -> str:
    """Assign a human-readable neighborhood/zone using OSM address hints or nearest anchor."""
    addr_hint = " ".join(
        str(osm_tags.get(k, ""))
        for k in ("addr:suburb", "addr:neighbourhood", "addr:quarter", "addr:district", "addr:street")
    ).lower()

    if addr_hint.strip():
        for zone in city_config.zones:
            if any(alias in addr_hint for alias in zone.aliases):
                return zone.name

    best_zone: str | None = None
    best_dist_km = float("inf")
    for zone in city_config.zones:
        dist_km = haversine_km(lat, lon, zone.lat, zone.lon)
        if dist_km <= zone.radius_km and dist_km < best_dist_km:
            best_dist_km = dist_km
            best_zone = zone.name

    if best_zone is not None:
        return best_zone
    return city_config.default_area
