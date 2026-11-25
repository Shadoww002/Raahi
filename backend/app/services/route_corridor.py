"""Corridor food-stop matching along a scheduled itinerary day's route polyline."""

from __future__ import annotations

import math

from app.config.city_loader import CityConfig
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.models.place import Place, PlaceCategory
from app.models.plan import CorridorFoodStop, PlanDay, StopRole
from app.models.profile import DietPreference, TripProfileInput
from app.recommender.engine import _has_non_veg_signal, recommend_places


def project_local_km(
    lat: float, lon: float, ref_lat: float, ref_lon: float
) -> tuple[float, float]:
    """Project WGS84 coordinates onto local tangent-plane kilometers around city center."""
    cos_lat = math.cos(math.radians(ref_lat))
    x_km = (lon - ref_lon) * 111.32 * cos_lat
    y_km = (lat - ref_lat) * 110.57
    return x_km, y_km


def point_to_segment_projection(
    p_xy: tuple[float, float],
    a_xy: tuple[float, float],
    b_xy: tuple[float, float],
) -> tuple[float, float]:
    """Return (perpendicular_distance_km, clamped_t) from point P to segment AB."""
    px, py = p_xy
    ax, ay = a_xy
    bx, by = b_xy
    vx = bx - ax
    vy = by - ay
    seg_len_sq = vx * vx + vy * vy
    if seg_len_sq <= 1e-12:
        return math.hypot(px - ax, py - ay), 0.0
    t = ((px - ax) * vx + (py - ay) * vy) / seg_len_sq
    t_clamped = max(0.0, min(1.0, t))
    cx = ax + t_clamped * vx
    cy = ay + t_clamped * vy
    return math.hypot(px - cx, py - cy), t_clamped


def _build_day_segments(
    day: PlanDay, ref_lat: float, ref_lon: float
) -> tuple[list[tuple[tuple[float, float], tuple[float, float], int, float, float]], float]:
    """Return list of (a_xy, b_xy, leg_index, start_s, seg_len) and total length in km."""
    segments: list[tuple[tuple[float, float], tuple[float, float], int, float, float]] = []
    cum_s = 0.0

    for leg_idx, leg in enumerate(day.legs):
        coords = leg.geometry_coords
        if len(coords) < 2 and leg_idx + 1 < len(day.stops):
            s_a = day.stops[leg_idx].place
            s_b = day.stops[leg_idx + 1].place
            coords = [[s_a.lon, s_a.lat], [s_b.lon, s_b.lat]]

        for v_idx in range(len(coords) - 1):
            lon1, lat1 = coords[v_idx][0], coords[v_idx][1]
            lon2, lat2 = coords[v_idx + 1][0], coords[v_idx + 1][1]
            a_xy = project_local_km(lat1, lon1, ref_lat, ref_lon)
            b_xy = project_local_km(lat2, lon2, ref_lat, ref_lon)
            seg_len = math.hypot(b_xy[0] - a_xy[0], b_xy[1] - a_xy[1])
            if seg_len <= 1e-6:
                continue
            segments.append((a_xy, b_xy, leg_idx, cum_s, seg_len))
            cum_s += seg_len

    return segments, cum_s


def find_corridor_food_stops(
    day: PlanDay,
    all_places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    *,
    max_corridor_km: float = 0.85,
    limit: int = 6,
    rec_cfg: RecommenderConfig | None = None,
) -> list[CorridorFoodStop]:
    """Find popular diet-compatible food stops along a day's planned route."""
    ref_lat, ref_lon = city_cfg.center.lat, city_cfg.center.lon
    segments, total_len = _build_day_segments(day, ref_lat, ref_lon)
    if not segments or total_len <= 1e-6:
        return []

    scheduled_ids = {
        s.place.place_id
        for s in day.stops
        if s.role in {StopRole.LUNCH, StopRole.DINNER}
    }
    food_candidates = [
        p
        for p in all_places
        if p.category == PlaceCategory.FOOD and p.place_id not in scheduled_ids
    ]
    if profile.diet in {DietPreference.VEG, DietPreference.JAIN, DietPreference.VEGAN}:
        food_candidates = [p for p in food_candidates if not _has_non_veg_signal(p)]

    if not food_candidates:
        return []

    cfg = rec_cfg or load_recommender_config()
    scored_food, *_ = recommend_places(
        places=food_candidates,
        profile=profile,
        city_cfg=city_cfg,
        category=PlaceCategory.FOOD,
        limit=len(food_candidates),
        config=cfg,
    )

    corridor_matches: list[tuple[float, CorridorFoodStop]] = []
    for sp in scored_food:
        p = sp.place
        p_xy = project_local_km(p.lat, p.lon, ref_lat, ref_lon)

        best_dist = float("inf")
        best_leg_idx = 0
        best_progress = 0.0
        for a_xy, b_xy, leg_idx, start_s, seg_len in segments:
            d_km, t_clamped = point_to_segment_projection(p_xy, a_xy, b_xy)
            if d_km < best_dist:
                best_dist = d_km
                best_leg_idx = leg_idx
                best_progress = (start_s + t_clamped * seg_len) / total_len

        if best_dist <= max_corridor_km:
            utility = sp.score - 15.0 * best_dist
            why = (
                f"{best_dist:.2f} km off route (Leg {best_leg_idx + 1}) · "
                f"{sp.why_this}"
            )
            corridor_matches.append(
                (
                    utility,
                    CorridorFoodStop(
                        place=p,
                        corridor_distance_km=round(best_dist, 2),
                        route_progress=round(min(1.0, max(0.0, best_progress)), 4),
                        near_leg_index=best_leg_idx,
                        score=sp.score,
                        why_this=why,
                    ),
                )
            )

    corridor_matches.sort(key=lambda item: (-item[0], item[1].place.place_id))
    chosen = [item[1] for item in corridor_matches[:limit]]
    # Present chronologically along the route from 0.0 -> 1.0
    chosen.sort(key=lambda c: (c.route_progress, c.corridor_distance_km, c.place.place_id))
    return chosen
