"""Routing and travel-time estimation service (OSRM optional + Haversine fallback).

Per AGENTS.md:
- Query OSRM public demo if enabled and available.
- Otherwise fall back deterministically to haversine * road_factor / avg_speed,
  clearly labeled as an estimate.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
from dataclasses import dataclass
from threading import Lock

import httpx

from app.config.planner_config import RoutingConfig
from app.services.geo import haversine_km

DEFAULT_OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
_ROUTE_CACHE: dict[tuple[float, float, float, float, str], RouteLegEstimate] = {}
_CACHE_LOCK = Lock()


@dataclass(frozen=True)
class RouteLegEstimate:
    """Travel distance, duration, provenance, and optional GeoJSON line geometry."""

    distance_km: float
    travel_min: int
    travel_source: str  # "haversine_estimate" | "osrm"
    travel_is_estimate: bool
    geometry_coords: list[list[float]]  # [[lon, lat], ...]


def estimate_travel_leg(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    routing_cfg: RoutingConfig,
) -> RouteLegEstimate:
    """Deterministic Haversine * road_factor / average_speed leg estimate."""
    straight_km = haversine_km(lat1, lon1, lat2, lon2)
    if straight_km < 0.02:
        return RouteLegEstimate(
            distance_km=0.0,
            travel_min=0,
            travel_source="haversine_estimate",
            travel_is_estimate=True,
            geometry_coords=[[lon1, lat1], [lon2, lat2]],
        )

    road_km = round(straight_km * routing_cfg.road_tortuosity_factor, 2)
    raw_min = math.ceil((road_km / routing_cfg.average_speed_kmh) * 60.0)
    travel_min = max(routing_cfg.min_leg_minutes, int(raw_min))
    return RouteLegEstimate(
        distance_km=road_km,
        travel_min=travel_min,
        travel_source="haversine_estimate",
        travel_is_estimate=True,
        geometry_coords=[[round(lon1, 6), round(lat1, 6)], [round(lon2, 6), round(lat2, 6)]],
    )


def fetch_osrm_route_leg(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    routing_cfg: RoutingConfig,
    osrm_base_url: str = DEFAULT_OSRM_URL,
    timeout_s: float = 3.0,
) -> RouteLegEstimate:
    """Fetch road route from OSRM public demo; fall back cleanly on any failure."""
    fallback = estimate_travel_leg(lat1, lon1, lat2, lon2, routing_cfg)
    if fallback.distance_km == 0.0:
        return fallback

    cache_key = (round(lat1, 4), round(lon1, 4), round(lat2, 4), round(lon2, 4), osrm_base_url)
    with _CACHE_LOCK:
        cached = _ROUTE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    url = (
        f"{osrm_base_url}/{lon1:.6f},{lat1:.6f};{lon2:.6f},{lat2:.6f}"
        "?overview=full&geometries=geojson"
    )
    try:
        with httpx.Client(timeout=timeout_s) as client:
            resp = client.get(url, headers={"User-Agent": "Raahi-Travel/0.1"})
            resp.raise_for_status()
            data = resp.json()
        routes = data.get("routes") or []
        if not routes:
            return fallback
        route = routes[0]
        dist_km = round(float(route["distance"]) / 1000.0, 2)
        dur_min = max(routing_cfg.min_leg_minutes, int(math.ceil(float(route["duration"]) / 60.0)))
        coords = route.get("geometry", {}).get("coordinates") or fallback.geometry_coords
        result = RouteLegEstimate(
            distance_km=dist_km,
            travel_min=dur_min,
            travel_source="osrm",
            travel_is_estimate=False,
            geometry_coords=coords,
        )
        with _CACHE_LOCK:
            if len(_ROUTE_CACHE) < 1024:
                _ROUTE_CACHE[cache_key] = result
        return result
    except Exception:
        return fallback


def fetch_osrm_legs_batch(
    coords_pairs: list[tuple[float, float, float, float]],
    routing_cfg: RoutingConfig,
    osrm_base_url: str = DEFAULT_OSRM_URL,
    timeout_s: float = 3.0,
) -> list[RouteLegEstimate]:
    """Fetch multiple road route legs concurrently with cache and haversine fallback."""
    if not coords_pairs:
        return []
    with ThreadPoolExecutor(max_workers=min(4, len(coords_pairs))) as pool:
        futures = [
            pool.submit(
                fetch_osrm_route_leg,
                lat1,
                lon1,
                lat2,
                lon2,
                routing_cfg,
                osrm_base_url,
                timeout_s,
            )
            for lat1, lon1, lat2, lon2 in coords_pairs
        ]
        return [f.result() for f in futures]
