"""Deterministic day re-planner for closures, rain, and running-late disruptions.

Reuses the core day timeline simulator and 10-constraint validator so every
adapted itinerary continues to satisfy opening hours, meals, mobility, and budget.
"""

from __future__ import annotations

from app.config.city_loader import CityConfig
from app.config.planner_config import PlannerConfig, load_planner_config
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.models.place import IndoorOutdoor, Place
from app.models.plan import (
    PlanDay,
    ReplanReason,
    ReplanRequest,
    ReplanResponse,
    ScheduledStop,
    StopRole,
    TripPlan,
)
from app.models.recommendation import ScoredPlace
from app.planner.engine import (
    _min_to_hhmm,
    _prepare_attraction_pool,
    _prepare_food_pool,
    _simulate_day_schedule,
)
from app.planner.validator import validate_plan
from app.services.geo import haversine_km
from app.services.routing import estimate_travel_leg


def _stop_to_scored(stop: ScheduledStop) -> ScoredPlace:
    return ScoredPlace(
        place=stop.place,
        score=stop.score,
        base_score=stop.score,
        distance_km=0.0,
        factors=[],
        why_this=stop.why_this,
    )


def _split_day_stops(
    day: PlanDay,
) -> tuple[list[ScoredPlace], list[ScoredPlace], ScoredPlace | None, ScoredPlace | None]:
    morning_attrs: list[ScoredPlace] = []
    afternoon_attrs: list[ScoredPlace] = []
    lunch: ScoredPlace | None = None
    dinner: ScoredPlace | None = None
    seen_lunch = False

    for stop in day.stops:
        if stop.role == StopRole.LUNCH:
            lunch = _stop_to_scored(stop)
            seen_lunch = True
        elif stop.role == StopRole.DINNER:
            dinner = _stop_to_scored(stop)
        elif stop.role == StopRole.ATTRACTION:
            if seen_lunch:
                afternoon_attrs.append(_stop_to_scored(stop))
            else:
                morning_attrs.append(_stop_to_scored(stop))
    return morning_attrs, afternoon_attrs, lunch, dinner


def _stay_scored(plan: TripPlan) -> ScoredPlace:
    return ScoredPlace(
        place=plan.base_stay,
        score=80.0,
        base_score=80.0,
        distance_km=0.0,
        factors=[],
        why_this=plan.stay_why_this,
    )


def _trip_used_ids(plan: TripPlan, role: StopRole) -> set[str]:
    return {
        s.place.place_id
        for d in plan.days
        for s in d.stops
        if s.role == role
    }


def _repack_day_into_plan(
    plan: TripPlan,
    day_idx: int,
    rebuilt_day: PlanDay,
    dropped_places: list[Place],
    added_ids: set[str],
    cfg: PlannerConfig,
) -> TripPlan:
    orig_day = plan.days[day_idx]
    new_alts = dropped_places + [
        alt
        for alt in orig_day.alternatives
        if alt.place_id not in added_ids and all(d.place_id != alt.place_id for d in dropped_places)
    ]
    final_day = rebuilt_day.model_copy(
        update={
            "tips": orig_day.tips,
            "alternatives": new_alts[:4],
        }
    )
    new_days = list(plan.days)
    new_days[day_idx] = final_day
    updated = plan.model_copy(
        update={
            "days": new_days,
            "total_estimated_cost_inr": sum(d.estimated_total_inr for d in new_days),
            "total_distance_km": round(sum(d.total_distance_km for d in new_days), 2),
        }
    )
    validation = validate_plan(updated, profile=plan.profile_used, config=cfg)
    return updated.model_copy(update={"validation": validation})


def _replan_closed(
    plan: TripPlan,
    day_idx: int,
    closed_place_id: str | None,
    all_places: list[Place],
    city_cfg: CityConfig,
    cfg: PlannerConfig,
    rec_cfg: RecommenderConfig,
) -> ReplanResponse:
    target_day = plan.days[day_idx]
    profile = plan.profile_used
    stay = _stay_scored(plan)
    morning, afternoon, lunch, dinner = _split_day_stops(target_day)

    target_stop: ScheduledStop | None = None
    for s in target_day.stops:
        if s.role in {StopRole.ATTRACTION, StopRole.LUNCH, StopRole.DINNER}:
            if closed_place_id is None or s.place.place_id == closed_place_id:
                if closed_place_id is not None or s.role == StopRole.ATTRACTION:
                    target_stop = s
                    break

    if target_stop is None:
        raise ValueError(
            f"Stop {closed_place_id or '(attraction)'!r} not found on Day {target_day.day_number}."
        )

    closed_id = target_stop.place.place_id
    closed_name = target_stop.place.name
    anchor = target_stop.place

    if target_stop.role in {StopRole.LUNCH, StopRole.DINNER}:
        used_food = _trip_used_ids(plan, StopRole.LUNCH) | _trip_used_ids(plan, StopRole.DINNER) | {closed_id}
        food_pool = [
            f for f in _prepare_food_pool(all_places, profile, city_cfg, rec_cfg, cfg, plan.demo_mode)
            if f.place.place_id not in used_food
        ]
        food_pool.sort(
            key=lambda f: (
                -f.score + estimate_travel_leg(anchor.lat, anchor.lon, f.place.lat, f.place.lon, cfg.routing).distance_km * 1.5,
                f.place.place_id,
            )
        )
        for cand in food_pool:
            cand_meal = cand.model_copy(
                update={
                    "why_this": f"Closed-spot replacement near {anchor.area}. {cand.why_this}"
                }
            )
            rebuilt = _simulate_day_schedule(
                day_number=target_day.day_number,
                stay=stay,
                morning_attrs=morning,
                afternoon_attrs=afternoon,
                lunch=cand_meal if target_stop.role == StopRole.LUNCH else lunch,
                dinner=cand_meal if target_stop.role == StopRole.DINNER else dinner,
                profile=profile,
                cfg=cfg,
            )
            if rebuilt is not None:
                updated = _repack_day_into_plan(
                    plan, day_idx, rebuilt, [], {cand.place.place_id}, cfg
                )
                return ReplanResponse(
                    plan=updated,
                    reason=ReplanReason.CLOSED,
                    day_number=target_day.day_number,
                    changes_made=[
                        f"Replaced closed {target_stop.role.value} stop '{closed_name}' with '{cand.place.name}'."
                    ],
                    dropped_place_names=[closed_name],
                    added_place_names=[cand.place.name],
                    new_start_time=rebuilt.stops[0].departure_time,
                )
        raise ValueError(f"Could not find a feasible meal replacement for '{closed_name}'.")

    used_attrs = _trip_used_ids(plan, StopRole.ATTRACTION) | {closed_id}
    attr_pool = [
        a for a in _prepare_attraction_pool(all_places, profile, city_cfg, rec_cfg, cfg, plan.demo_mode)
        if a.place.place_id not in used_attrs
    ]
    attr_pool.sort(
        key=lambda a: (
            -a.score + estimate_travel_leg(anchor.lat, anchor.lon, a.place.lat, a.place.lon, cfg.routing).distance_km * 1.2,
            a.place.place_id,
        )
    )

    in_morning = any(a.place.place_id == closed_id for a in morning)
    for cand in attr_pool:
        cand_tagged = cand.model_copy(
            update={
                "why_this": f"Replacement for closed '{closed_name}'. {cand.why_this}"
            }
        )
        cand_morning = [
            cand_tagged if a.place.place_id == closed_id else a for a in morning
        ] if in_morning else morning
        cand_afternoon = [
            cand_tagged if a.place.place_id == closed_id else a for a in afternoon
        ] if not in_morning else afternoon
        rebuilt = _simulate_day_schedule(
            day_number=target_day.day_number,
            stay=stay,
            morning_attrs=cand_morning,
            afternoon_attrs=cand_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
        )
        if rebuilt is not None:
            updated = _repack_day_into_plan(
                plan, day_idx, rebuilt, [anchor], {cand.place.place_id}, cfg
            )
            return ReplanResponse(
                plan=updated,
                reason=ReplanReason.CLOSED,
                day_number=target_day.day_number,
                changes_made=[
                    f"Replaced closed attraction '{closed_name}' with '{cand.place.name}'."
                ],
                dropped_place_names=[closed_name],
                added_place_names=[cand.place.name],
                new_start_time=rebuilt.stops[0].departure_time,
            )

    # Fallback: gracefully remove closed attraction so the remaining stops stay feasible
    rebuilt = _simulate_day_schedule(
        day_number=target_day.day_number,
        stay=stay,
        morning_attrs=[a for a in morning if a.place.place_id != closed_id],
        afternoon_attrs=[a for a in afternoon if a.place.place_id != closed_id],
        lunch=lunch,
        dinner=dinner,
        profile=profile,
        cfg=cfg,
    )
    if rebuilt is None:
        raise ValueError(f"Could not repair Day {target_day.day_number} after closing '{closed_name}'.")
    updated = _repack_day_into_plan(plan, day_idx, rebuilt, [], set(), cfg)
    return ReplanResponse(
        plan=updated,
        reason=ReplanReason.CLOSED,
        day_number=target_day.day_number,
        changes_made=[
            f"Removed closed '{closed_name}' so remaining Day {target_day.day_number} stops stay comfortably within opening hours."
        ],
        dropped_place_names=[closed_name],
        added_place_names=[],
        new_start_time=rebuilt.stops[0].departure_time,
    )


def _replan_rain(
    plan: TripPlan,
    day_idx: int,
    all_places: list[Place],
    city_cfg: CityConfig,
    cfg: PlannerConfig,
    rec_cfg: RecommenderConfig,
) -> ReplanResponse:
    target_day = plan.days[day_idx]
    profile = plan.profile_used
    stay = _stay_scored(plan)
    morning, afternoon, lunch, dinner = _split_day_stops(target_day)

    used_attrs = _trip_used_ids(plan, StopRole.ATTRACTION)
    attr_pool = [
        a for a in _prepare_attraction_pool(all_places, profile, city_cfg, rec_cfg, cfg, plan.demo_mode)
        if a.place.place_id not in used_attrs
    ]
    indoor_first = [
        a for a in attr_pool if a.place.indoor_outdoor == IndoorOutdoor.INDOOR
    ] + [
        a for a in attr_pool if a.place.indoor_outdoor == IndoorOutdoor.MIXED
    ]

    changes: list[str] = []
    dropped: list[Place] = []
    added_names: list[str] = []
    added_ids: set[str] = set()

    def _swap_outdoor_list(slot_list: list[ScoredPlace]) -> list[ScoredPlace]:
        nonlocal indoor_first
        new_list: list[ScoredPlace] = []
        for idx, item in enumerate(slot_list):
            if item.place.indoor_outdoor != IndoorOutdoor.OUTDOOR:
                new_list.append(item)
                continue
            swapped = False
            for cand_idx, cand in enumerate(indoor_first):
                cand_tagged = cand.model_copy(
                    update={
                        "why_this": f"Rain-safe ({cand.place.indoor_outdoor.value}) swap for '{item.place.name}'. {cand.why_this}"
                    }
                )
                trial_morning = (
                    new_list + [cand_tagged] + slot_list[idx + 1 :]
                    if slot_list is morning
                    else morning
                )
                trial_afternoon = (
                    new_list + [cand_tagged] + slot_list[idx + 1 :]
                    if slot_list is afternoon
                    else afternoon
                )
                if _simulate_day_schedule(
                    day_number=target_day.day_number,
                    stay=stay,
                    morning_attrs=trial_morning,
                    afternoon_attrs=trial_afternoon,
                    lunch=lunch,
                    dinner=dinner,
                    profile=profile,
                    cfg=cfg,
                ) is not None:
                    new_list.append(cand_tagged)
                    changes.append(
                        f"Rain swap: replaced outdoor '{item.place.name}' with sheltered '{cand.place.name}'."
                    )
                    dropped.append(item.place)
                    added_names.append(cand.place.name)
                    added_ids.add(cand.place.place_id)
                    indoor_first = [c for j, c in enumerate(indoor_first) if j != cand_idx]
                    swapped = True
                    break
            if not swapped:
                new_list.append(item)
        return new_list

    morning = _swap_outdoor_list(morning)
    afternoon = _swap_outdoor_list(afternoon)

    if not changes:
        return ReplanResponse(
            plan=plan,
            reason=ReplanReason.RAIN,
            day_number=target_day.day_number,
            changes_made=[
                f"Day {target_day.day_number} has no exposed outdoor attractions requiring a rain swap."
            ],
            dropped_place_names=[],
            added_place_names=[],
            new_start_time=target_day.stops[0].departure_time,
        )

    rebuilt = _simulate_day_schedule(
        day_number=target_day.day_number,
        stay=stay,
        morning_attrs=morning,
        afternoon_attrs=afternoon,
        lunch=lunch,
        dinner=dinner,
        profile=profile,
        cfg=cfg,
    )
    if rebuilt is None:
        raise ValueError(f"Could not rebuild rain-safe schedule for Day {target_day.day_number}.")

    updated = _repack_day_into_plan(plan, day_idx, rebuilt, dropped, added_ids, cfg)
    return ReplanResponse(
        plan=updated,
        reason=ReplanReason.RAIN,
        day_number=target_day.day_number,
        changes_made=changes,
        dropped_place_names=[d.name for d in dropped],
        added_place_names=added_names,
        new_start_time=rebuilt.stops[0].departure_time,
    )


def _replan_late(
    plan: TripPlan,
    day_idx: int,
    delay_minutes: int,
    cfg: PlannerConfig,
) -> ReplanResponse:
    target_day = plan.days[day_idx]
    profile = plan.profile_used
    stay = _stay_scored(plan)
    pace_cfg = cfg.pace_limits[profile.pace.value]
    morning, afternoon, lunch, dinner = _split_day_stops(target_day)

    # Cumulative shift relative to current Day departure time so sequential late alerts stack
    current_start = target_day.stops[0].departure_min if target_day.stops else pace_cfg.day_start_min
    shifted_start = min(1439, max(pace_cfg.day_start_min, current_start) + delay_minutes)
    dropped: list[Place] = []

    rebuilt = _simulate_day_schedule(
        day_number=target_day.day_number,
        stay=stay,
        morning_attrs=morning,
        afternoon_attrs=afternoon,
        lunch=lunch,
        dinner=dinner,
        profile=profile,
        cfg=cfg,
        day_start_override_min=shifted_start,
    )

    while rebuilt is None and (morning or afternoon):
        if morning and afternoon:
            # Drop lowest-scoring unlocked morning attraction first to protect lunch & afternoon window
            worst_m = min(morning, key=lambda x: x.score)
            worst_a = min(afternoon, key=lambda x: x.score)
            if worst_m.score <= worst_a.score:
                morning.remove(worst_m)
                dropped.append(worst_m.place)
            else:
                afternoon.remove(worst_a)
                dropped.append(worst_a.place)
        elif morning:
            worst = min(morning, key=lambda x: x.score)
            morning.remove(worst)
            dropped.append(worst.place)
        else:
            worst = min(afternoon, key=lambda x: x.score)
            afternoon.remove(worst)
            dropped.append(worst.place)

        rebuilt = _simulate_day_schedule(
            day_number=target_day.day_number,
            stay=stay,
            morning_attrs=morning,
            afternoon_attrs=afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            day_start_override_min=shifted_start,
        )

    if rebuilt is None:
        raise ValueError(
            f"Starting Day {target_day.day_number} at {_min_to_hhmm(shifted_start)} pushes past required meal or closing windows."
        )

    new_start_str = rebuilt.stops[0].departure_time
    changes = [
        f"Shifted Day {target_day.day_number} start forward by +{delay_minutes} min (now starts {new_start_str})."
    ]
    if dropped:
        changes.append(
            f"Deferred {', '.join(d.name for d in dropped)} to keep closing hours and meals feasible."
        )
    else:
        changes.append("All planned attractions and meals still fit cleanly without drops.")

    updated = _repack_day_into_plan(plan, day_idx, rebuilt, dropped, set(), cfg)
    return ReplanResponse(
        plan=updated,
        reason=ReplanReason.LATE,
        day_number=target_day.day_number,
        changes_made=changes,
        dropped_place_names=[d.name for d in dropped],
        added_place_names=[],
        new_start_time=new_start_str,
    )


def replan_day_in_plan(
    *,
    plan: TripPlan,
    req: ReplanRequest,
    all_places: list[Place],
    city_cfg: CityConfig,
    planner_cfg: PlannerConfig | None = None,
    rec_cfg: RecommenderConfig | None = None,
) -> ReplanResponse:
    """Adapt one day of a TripPlan deterministically for closure, rain, or delay."""
    cfg = planner_cfg or load_planner_config()
    r_cfg = rec_cfg or load_recommender_config()

    day_idx = req.day_number - 1
    if not (0 <= day_idx < len(plan.days)):
        raise ValueError(
            f"Invalid day_number {req.day_number}; itinerary has {len(plan.days)} days."
        )

    if req.reason == ReplanReason.CLOSED:
        return _replan_closed(
            plan, day_idx, req.closed_place_id, all_places, city_cfg, cfg, r_cfg
        )
    if req.reason == ReplanReason.RAIN:
        return _replan_rain(plan, day_idx, all_places, city_cfg, cfg, r_cfg)
    return _replan_late(plan, day_idx, req.delay_minutes, cfg)
