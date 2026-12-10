"""User-controlled incremental itinerary editing with lock preservation and full validation."""

from __future__ import annotations

from app.config.city_loader import CityConfig
from app.config.planner_config import PlannerConfig, load_planner_config
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.models.place import Place, PlaceCategory
from app.models.plan import (
    PlanEditAction,
    PlanEditRequest,
    ScheduledStop,
    StopRole,
    TripPlan,
)
from app.models.recommendation import ScoredPlace
from app.planner.engine import (
    _greedy_pick_attraction,
    _prepare_attraction_pool,
    _simulate_day_schedule,
    generate_itinerary,
)
from app.planner.replanner import _split_day_stops, _stay_scored, _stop_to_scored, _trip_used_ids
from app.planner.validator import validate_plan
from app.recommender.engine import recommend_places


def _repack_single_day(plan: TripPlan, day_idx: int, rebuilt, cfg: PlannerConfig) -> TripPlan:
    orig_day = plan.days[day_idx]
    rebuilt = rebuilt.model_copy(
        update={
            "tips": orig_day.tips,
            "alternatives": orig_day.alternatives,
        }
    )
    new_days = list(plan.days)
    new_days[day_idx] = rebuilt
    updated = plan.model_copy(
        update={
            "days": new_days,
            "total_estimated_cost_inr": sum(d.estimated_total_inr for d in new_days),
            "total_distance_km": round(sum(d.total_distance_km for d in new_days), 2),
        }
    )
    validation = validate_plan(updated, profile=updated.profile_used, config=cfg)
    if not validation.passed:
        raise ValueError("; ".join(validation.violations))
    return updated.model_copy(update={"validation": validation})


def _carry_stop_flags(new_day, orig_day) -> object:
    by_id = {s.place.place_id: (s.locked, s.status) for s in orig_day.stops}
    patched_stops = []
    for s in new_day.stops:
        if s.place.place_id in by_id:
            locked, st = by_id[s.place.place_id]
            patched_stops.append(s.model_copy(update={"locked": locked, "status": st}))
        else:
            patched_stops.append(s)
    return new_day.model_copy(update={"stops": patched_stops})


def apply_plan_edit(
    *,
    plan: TripPlan,
    req: PlanEditRequest,
    all_places: list[Place],
    city_cfg: CityConfig,
    planner_cfg: PlannerConfig | None = None,
    rec_cfg: RecommenderConfig | None = None,
) -> TripPlan:
    """Apply an incremental user edit cleanly without throwing away locked choices."""
    cfg = planner_cfg or load_planner_config()
    r_cfg = rec_cfg or load_recommender_config()

    day_idx = req.day_number - 1
    if not (0 <= day_idx < len(plan.days)):
        raise ValueError(f"Invalid day_number {req.day_number}; trip has {len(plan.days)} day(s).")

    target_day = plan.days[day_idx]
    profile = plan.profile_used
    stay = _stay_scored(plan)
    morning, afternoon, lunch, dinner = _split_day_stops(target_day)
    place_map = {p.place_id: p for p in all_places}

    if req.action in {PlanEditAction.LOCK_STOP, PlanEditAction.UNLOCK_STOP}:
        if not req.place_id:
            raise ValueError("place_id is required to lock or unlock a stop.")
        lock_val = req.action == PlanEditAction.LOCK_STOP
        found = False
        new_stops = []
        for s in target_day.stops:
            if s.place.place_id == req.place_id:
                found = True
                new_stops.append(s.model_copy(update={"locked": lock_val}))
            else:
                new_stops.append(s)
        if not found:
            raise ValueError(f"Stop {req.place_id!r} not found on Day {req.day_number}.")
        new_days = list(plan.days)
        new_days[day_idx] = target_day.model_copy(update={"stops": new_stops})
        return plan.model_copy(update={"days": new_days})

    if req.action == PlanEditAction.SET_STOP_STATUS:
        if not req.place_id or not req.status:
            raise ValueError("place_id and status are required for set_stop_status.")
        found = False
        new_stops = []
        for s in target_day.stops:
            if s.place.place_id == req.place_id:
                found = True
                new_stops.append(s.model_copy(update={"status": req.status}))
            else:
                new_stops.append(s)
        if not found:
            raise ValueError(f"Stop {req.place_id!r} not found on Day {req.day_number}.")
        new_days = list(plan.days)
        new_days[day_idx] = target_day.model_copy(update={"stops": new_stops})
        return plan.model_copy(update={"days": new_days})

    if req.action == PlanEditAction.REMOVE_STOP:
        if not req.place_id:
            raise ValueError("place_id is required for remove_stop.")
        in_morning = [a for a in morning if a.place.place_id != req.place_id]
        in_afternoon = [a for a in afternoon if a.place.place_id != req.place_id]
        if len(in_morning) == len(morning) and len(in_afternoon) == len(afternoon):
            raise ValueError("Only sightseeing stops can be removed directly (meals stay anchored).")
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=in_morning,
            afternoon_attrs=in_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
        )
        if rebuilt is None:
            raise ValueError(f"Could not rebuild Day {req.day_number} after removing stop.")
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        removed_obj = place_map.get(req.place_id)
        if removed_obj:
            alts = [removed_obj] + [a for a in target_day.alternatives if a.place_id != req.place_id]
            rebuilt = rebuilt.model_copy(update={"alternatives": alts[:4]})
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.ADD_STOP:
        if not req.place_id or req.place_id not in place_map:
            raise ValueError("Valid place_id is required to add a stop.")
        new_place = place_map[req.place_id]
        if new_place.category != PlaceCategory.ATTRACTION:
            raise ValueError("Use swap for stay/food changes, or select an attraction/viewpoint/landmark.")
        used_all = _trip_used_ids(plan, StopRole.ATTRACTION)
        if req.place_id in used_all:
            raise ValueError(f"'{new_place.name}' is already scheduled in your itinerary.")
        scored_new, *_ = recommend_places(
            places=[new_place],
            profile=profile,
            city_cfg=city_cfg,
            demo_mode=plan.demo_mode,
            limit=1,
            config=r_cfg,
        )
        new_sp = scored_new[0]
        # Try afternoon slot first unless best in morning, else morning
        trial_orders = (
            [(morning, afternoon + [new_sp]), (morning + [new_sp], afternoon)]
            if new_place.best_time_of_day.value != "morning"
            else [(morning + [new_sp], afternoon), (morning, afternoon + [new_sp])]
        )
        rebuilt = None
        for m_try, a_try in trial_orders:
            rebuilt = _simulate_day_schedule(
                day_number=req.day_number,
                stay=stay,
                morning_attrs=m_try,
                afternoon_attrs=a_try,
                lunch=lunch,
                dinner=dinner,
                profile=profile,
                cfg=cfg,
            )
            if rebuilt is not None:
                break
        if rebuilt is None:
            raise ValueError(
                f"Adding '{new_place.name}' exceeds Day {req.day_number} opening hours, energy pace limit, or daily budget."
            )
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.REORDER_STOPS:
        if not req.ordered_place_ids:
            raise ValueError("ordered_place_ids list is required to reorder stops.")
        attr_by_id = {a.place.place_id: a for a in morning + afternoon}
        ordered_items = [attr_by_id[pid] for pid in req.ordered_place_ids if pid in attr_by_id]
        if len(ordered_items) != len(attr_by_id):
            raise ValueError("ordered_place_ids must include every attraction stop on the day.")
        split_at = min(len(morning), len(ordered_items))
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=ordered_items[:split_at],
            afternoon_attrs=ordered_items[split_at:],
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
        )
        if rebuilt is None:
            # Try shifting split across lunch
            for alt_split in range(len(ordered_items) + 1):
                rebuilt = _simulate_day_schedule(
                    day_number=req.day_number,
                    stay=stay,
                    morning_attrs=ordered_items[:alt_split],
                    afternoon_attrs=ordered_items[alt_split:],
                    lunch=lunch,
                    dinner=dinner,
                    profile=profile,
                    cfg=cfg,
                )
                if rebuilt is not None:
                    break
        if rebuilt is None:
            raise ValueError(
                "Requested stop order conflicts with opening hours or lunch/dinner windows."
            )
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.UPDATE_PREFERENCES:
        updates: dict = {}
        if req.pace is not None:
            updates["pace"] = req.pace
        if req.daily_budget_inr is not None:
            updates["daily_budget_inr"] = req.daily_budget_inr
            updates["total_budget_inr"] = req.daily_budget_inr * profile.duration_days
        if not updates:
            raise ValueError("Specify pace or daily_budget_inr for update_preferences.")
        new_profile = profile.model_copy(update=updates)
        regenerated = generate_itinerary(
            places=all_places,
            profile=new_profile,
            city_cfg=city_cfg,
            demo_mode=plan.demo_mode,
            use_osrm=False,
            planner_cfg=cfg,
            rec_cfg=r_cfg,
        )
        return regenerated.model_copy(
            update={
                "plan_id": plan.plan_id,
                "profile_id": plan.profile_id,
            }
        )

    if req.action == PlanEditAction.REGENERATE_UNLOCKED:
        locked_ids = {
            s.place.place_id
            for s in target_day.stops
            if s.role == StopRole.ATTRACTION and s.locked
        }
        locked_morning = [a for a in morning if a.place.place_id in locked_ids]
        locked_afternoon = [a for a in afternoon if a.place.place_id in locked_ids]

        used_elsewhere = {
            s.place.place_id
            for d in plan.days
            if d.day_number != req.day_number
            for s in d.stops
            if s.role == StopRole.ATTRACTION
        }
        old_day_unlocked = {
            a.place.place_id for a in morning + afternoon if a.place.place_id not in locked_ids
        }
        used_ids = used_elsewhere | locked_ids | old_day_unlocked
        attr_pool = _prepare_attraction_pool(all_places, profile, city_cfg, r_cfg, cfg, plan.demo_mode)

        pace_cfg = cfg.pace_limits[profile.pace.value]
        new_morning = list(locked_morning)
        new_afternoon = list(locked_afternoon)

        curr_dep = pace_cfg.day_start_min
        curr_place = stay.place
        for lm in new_morning:
            curr_dep += 15 + (lm.place.estimated_duration_min or 60)
            curr_place = lm.place

        while len(new_morning) + len(new_afternoon) < pace_cfg.max_attractions:
            picked = _greedy_pick_attraction(
                attr_pool=attr_pool,
                used_attr_ids=used_ids,
                day_subcategories=[a.place.subcategory for a in new_morning + new_afternoon],
                trip_subcategories=[],
                curr_place=curr_place,
                curr_dep_min=max(curr_dep, cfg.meal_windows.lunch_latest_min if not new_morning else curr_dep),
                buffer_min=pace_cfg.buffer_min,
                latest_depart_min=cfg.meal_windows.dinner_latest_min - 60,
                remaining_active_min=220,
                remaining_budget_inr=profile.daily_budget_inr,
                profile=profile,
                cfg=cfg,
            )
            if picked is None:
                break
            used_ids.add(picked.place.place_id)
            if len(new_morning) < max(1, pace_cfg.max_attractions // 2):
                new_morning.append(picked)
            else:
                new_afternoon.append(picked)
            curr_dep += 20 + (picked.place.estimated_duration_min or 60)
            curr_place = picked.place

        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=new_morning,
            afternoon_attrs=new_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
        )
        if rebuilt is None:
            # Fall back to locked stops only so locked selections never drop
            rebuilt = _simulate_day_schedule(
                day_number=req.day_number,
                stay=stay,
                morning_attrs=locked_morning,
                afternoon_attrs=locked_afternoon,
                lunch=lunch,
                dinner=dinner,
                profile=profile,
                cfg=cfg,
            )
        if rebuilt is None:
            raise ValueError(f"Could not regenerate Day {req.day_number} within constraints.")
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    raise ValueError(f"Unsupported plan edit action: {req.action}")
