"""Coordinated multi-city Rajasthan circuit planner wrapping validated single-city plans."""

from __future__ import annotations

from datetime import date, timedelta
import math

from sqlalchemy.orm import Session

from app.config.city_loader import CityConfig, list_city_ids, load_city_config
from app.models.plan import (
    IntercityTransitLeg,
    MultiCityCircuitRequest,
    MultiCityCircuitResponse,
    TripPlan,
)
from app.models.profile import TripProfileInput
from app.planner.engine import generate_itinerary
from app.services.geo import haversine_km
from app.services.place_query_service import load_places_from_db
from app.services.plan_service import save_plan
from app.services.transport_service import find_origin, load_transport_catalog, rank_transport_options


def _allocate_days(total_days: int, city_ids: list[str], explicit: list[int] | None) -> list[int]:
    if explicit is not None:
        if len(explicit) != len(city_ids) or any(d < 1 for d in explicit):
            raise ValueError("days_per_city must match city_ids length with >= 1 day per city.")
        return explicit

    n = len(city_ids)
    if total_days < n:
        raise ValueError(f"total_days ({total_days}) must be at least number of cities ({n}).")

    base = total_days // n
    rem = total_days % n
    alloc = [base + (1 if i < rem else 0) for i in range(n)]
    return alloc


def _build_intercity_leg(
    from_cfg: CityConfig,
    to_cfg: CityConfig,
    profile: TripProfileInput,
) -> IntercityTransitLeg:
    try:
        catalog = load_transport_catalog(to_cfg)
        origin = find_origin(catalog, from_cfg.city_id)
    except Exception:
        origin = None

    if origin is not None:
        ranked, _ = rank_transport_options(
            catalog=catalog,
            origin=origin,
            profile=profile,
        )
        best = ranked[0]
        return IntercityTransitLeg(
            from_city_id=from_cfg.city_id,
            to_city_id=to_cfg.city_id,
            from_city_name=from_cfg.display_name,
            to_city_name=to_cfg.display_name,
            mode=best.option.mode.value,
            recommended_title=best.option.title,
            duration_hours=best.option.duration_hours,
            estimated_cost_inr=best.estimated_one_way_group_inr,
            cost_is_estimate=True,
            notes=best.why_this,
            booking_link=best.option.deep_link,
        )

    # Distance-based road/rail estimate clearly labeled as estimate
    straight_km = haversine_km(
        from_cfg.center.lat, from_cfg.center.lon, to_cfg.center.lat, to_cfg.center.lon
    )
    road_km = round(straight_km * 1.25, 1)
    est_hours = round(max(1.5, road_km / 52.0), 1)
    est_inr = int(round(max(450, road_km * 4.0) * (1 if profile.group_size <= 3 else math.ceil(profile.group_size / 3))))
    return IntercityTransitLeg(
        from_city_id=from_cfg.city_id,
        to_city_name=to_cfg.display_name,
        to_city_id=to_cfg.city_id,
        from_city_name=from_cfg.display_name,
        mode="car" if profile.group_size >= 3 else "bus",
        recommended_title=f"Intercity Highway Cab / RSRTC Volvo (~{int(round(road_km))} km)",
        duration_hours=est_hours,
        estimated_cost_inr=est_inr,
        cost_is_estimate=True,
        notes="Estimated intercity highway leg based on city distance — confirm RSRTC / IRCTC / cab quote.",
        booking_link="https://www.redbus.in/",
    )


def generate_multi_city_circuit(
    *,
    db: Session,
    req: MultiCityCircuitRequest,
    owner_id: str | None = None,
) -> MultiCityCircuitResponse:
    """Build a coordinated multi-city Rajasthan circuit reusing deterministic per-city planning."""
    supported = set(list_city_ids())
    for cid in req.city_ids:
        if cid not in supported:
            raise ValueError(f"Unsupported city_id in circuit: {cid!r}")

    if len(set(req.city_ids)) < 2:
        raise ValueError("Select at least 2 distinct Rajasthan cities for a circuit.")

    alloc = _allocate_days(req.total_days, req.city_ids, req.days_per_city)
    base_profile = req.profile or TripProfileInput(
        city_id=req.city_ids[0],
        duration_days=req.total_days,
    )

    cursor_date: date | None = None
    if base_profile.start_date:
        try:
            cursor_date = date.fromisoformat(base_profile.start_date)
        except ValueError:
            cursor_date = None

    city_plans: list[TripPlan] = []
    intercity_legs: list[IntercityTransitLeg] = []
    city_configs: list[CityConfig] = []

    for idx, (cid, leg_days) in enumerate(zip(req.city_ids, alloc)):
        cfg = load_city_config(cid)
        city_configs.append(cfg)
        places = load_places_from_db(db, city_id=cid)

        leg_start = cursor_date.isoformat() if cursor_date else ""
        leg_end = (
            (cursor_date + timedelta(days=leg_days - 1)).isoformat()
            if cursor_date
            else ""
        )
        leg_profile = base_profile.model_copy(
            update={
                "city_id": cid,
                "duration_days": leg_days,
                "start_date": leg_start,
                "end_date": leg_end,
                "total_budget_inr": base_profile.daily_budget_inr * leg_days,
            }
        )
        plan = generate_itinerary(
            places=places,
            profile=leg_profile,
            city_cfg=cfg,
            demo_mode=req.demo_mode,
            use_osrm=req.use_osrm,
        )
        if req.save_legs and owner_id:
            plan = save_plan(
                db,
                plan,
                profile_id=None,
                owner_id=owner_id,
                is_demo=req.demo_mode,
            )
        city_plans.append(plan)

        if idx > 0:
            intercity_legs.append(_build_intercity_leg(city_configs[idx - 1], cfg, leg_profile))
        if cursor_date is not None:
            cursor_date += timedelta(days=leg_days)

    local_total = sum(p.total_estimated_cost_inr for p in city_plans)
    transit_total = sum(l.estimated_cost_inr for l in intercity_legs)
    title = " → ".join(c.display_name for c in city_configs) + f" ({sum(alloc)}-day Rajasthan Circuit)"

    return MultiCityCircuitResponse(
        circuit_title=title,
        total_days=sum(alloc),
        city_ids=req.city_ids,
        city_plans=city_plans,
        intercity_legs=intercity_legs,
        total_local_cost_inr=local_total,
        total_intercity_cost_inr=transit_total,
        total_estimated_cost_inr=local_total + transit_total,
        all_validations_passed=all(p.validation.passed for p in city_plans),
    )
