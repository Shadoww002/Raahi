"""User-controlled incremental itinerary editing with lock preservation and full validation."""

from __future__ import annotations

from app.config.city_loader import CityConfig
from app.config.planner_config import PlannerConfig, load_planner_config
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.models.place import BestTimeOfDay, Place, PlaceCategory
from app.models.plan import (
    PlanChangeDiff,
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


def _day_duration_overrides(day) -> dict[str, int]:
    """Preserve customized stop durations on a day across edits."""
    overrides: dict[str, int] = {}
    for stop in day.stops:
        if stop.role == StopRole.ATTRACTION and stop.duration_min > 0:
            default_dur = stop.place.estimated_duration_min or 60
            if stop.duration_min != default_dur:
                overrides[stop.place.place_id] = stop.duration_min
    return overrides


def build_plan_change_diff(
    original_plan: TripPlan,
    candidate_plan: TripPlan,
    edit_request: PlanEditRequest | None = None,
    applied: bool = False,
) -> PlanChangeDiff:
    """Summarize stop changes, locked preservation, travel time delta, and cost delta."""
    orig_attr_by_day = {
        d.day_number: [s.place.name for s in d.stops if s.role == StopRole.ATTRACTION]
        for d in original_plan.days
    }
    cand_attr_by_day = {
        d.day_number: [s.place.name for s in d.stops if s.role == StopRole.ATTRACTION]
        for d in candidate_plan.days
    }

    orig_all = [n for names in orig_attr_by_day.values() for n in names]
    cand_all = [n for names in cand_attr_by_day.values() for n in names]
    added_names = [n for n in cand_all if n not in orig_all]
    removed_names = [n for n in orig_all if n not in cand_all]

    preserved_locked: list[str] = []
    for d in original_plan.days:
        cand_names = set(cand_attr_by_day.get(d.day_number, []))
        for s in d.stops:
            if s.role == StopRole.ATTRACTION and s.locked:
                if s.place.name in cand_names or s.place.name in set(cand_all):
                    preserved_locked.append(s.place.name)

    orig_travel = sum(d.total_travel_min for d in original_plan.days)
    cand_travel = sum(d.total_travel_min for d in candidate_plan.days)
    travel_delta = cand_travel - orig_travel
    cost_delta = candidate_plan.total_estimated_cost_inr - original_plan.total_estimated_cost_inr

    summary: list[str] = []
    if removed_names:
        summary.append(f"Removed {', '.join(removed_names)}.")
    if added_names:
        summary.append(f"Added {', '.join(added_names)}.")
    for day_num in sorted(set(orig_attr_by_day) | set(cand_attr_by_day)):
        if orig_attr_by_day.get(day_num) != cand_attr_by_day.get(day_num) and not removed_names and not added_names:
            summary.append(f"Updated stop order/timing on Day {day_num}.")
    if candidate_plan.profile_used.pace != original_plan.profile_used.pace:
        summary.append(
            f"Adjusted pace from '{original_plan.profile_used.pace.value}' to '{candidate_plan.profile_used.pace.value}'."
        )
    if travel_delta < 0:
        summary.append(f"Reduced estimated travel time by {abs(travel_delta)} min.")
    elif travel_delta > 0:
        summary.append(f"Estimated travel time +{travel_delta} min.")
    if preserved_locked:
        summary.append(f"Preserved locked stops: {', '.join(dict.fromkeys(preserved_locked))}.")
    if not summary:
        summary.append("Updated itinerary details while retaining schedule feasibility.")

    return PlanChangeDiff(
        candidate_plan=candidate_plan,
        changes_summary=summary,
        added_place_names=added_names,
        removed_place_names=removed_names,
        preserved_locked_names=list(dict.fromkeys(preserved_locked)),
        travel_time_delta_min=travel_delta,
        cost_delta_inr=cost_delta,
        applied=applied,
        edit_request=edit_request,
    )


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


def _assert_not_locked(day, place_id: str) -> None:
    for stop in day.stops:
        if stop.place.place_id == place_id and stop.locked:
            raise ValueError(
                f"'{stop.place.name}' is locked. Unlock it first before removing, replacing, or moving it."
            )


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
        _assert_not_locked(target_day, req.place_id)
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
            duration_overrides=_day_duration_overrides(target_day),
        )
        if rebuilt is None:
            raise ValueError(f"Could not rebuild Day {req.day_number} after removing stop.")
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        removed_obj = place_map.get(req.place_id)
        if removed_obj:
            alts = [removed_obj] + [a for a in target_day.alternatives if a.place_id != req.place_id]
            rebuilt = rebuilt.model_copy(update={"alternatives": alts[:4]})
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.REPLACE_STOP:
        if not req.place_id or not req.replacement_place_id:
            raise ValueError("place_id and replacement_place_id are required for replace_stop.")
        if req.replacement_place_id not in place_map:
            raise ValueError("Replacement place not found in city dataset.")
        _assert_not_locked(target_day, req.place_id)
        new_place = place_map[req.replacement_place_id]
        used_other_days = {
            s.place.place_id
            for d in plan.days
            if d.day_number != req.day_number
            for s in d.stops
            if s.role == StopRole.ATTRACTION
        }
        if new_place.place_id in used_other_days:
            raise ValueError(f"'{new_place.name}' is already scheduled on another day.")
        scored_new, *_ = recommend_places(
            places=[new_place],
            profile=profile,
            city_cfg=city_cfg,
            demo_mode=plan.demo_mode,
            limit=1,
            config=r_cfg,
        )
        new_sp = scored_new[0]
        new_morning = [new_sp if a.place.place_id == req.place_id else a for a in morning]
        new_afternoon = [new_sp if a.place.place_id == req.place_id else a for a in afternoon]
        if all(a.place.place_id != new_place.place_id for a in new_morning + new_afternoon):
            raise ValueError(f"Stop {req.place_id!r} not found on Day {req.day_number}.")
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=new_morning,
            afternoon_attrs=new_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            duration_overrides=_day_duration_overrides(target_day),
        )
        if rebuilt is None:
            raise ValueError(
                f"Replacing with '{new_place.name}' conflicts with Day {req.day_number} hours or budget."
            )
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.UPDATE_DURATION:
        if not req.place_id or req.duration_min is None:
            raise ValueError("place_id and duration_min are required for update_duration.")
        if all(a.place.place_id != req.place_id for a in morning + afternoon):
            raise ValueError("Duration adjustments apply to scheduled attraction stops on that day.")
        overrides = _day_duration_overrides(target_day)
        overrides[req.place_id] = req.duration_min
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=morning,
            afternoon_attrs=afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            duration_overrides=overrides,
        )
        if rebuilt is None:
            raise ValueError(
                f"Setting {req.duration_min} min pushes Day {req.day_number} past closing hours or daily time limits."
            )
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    if req.action == PlanEditAction.MOVE_STOP:
        if not req.place_id or req.target_day_number is None:
            raise ValueError("place_id and target_day_number are required for move_stop.")
        if req.target_day_number == req.day_number:
            raise ValueError("Target day must differ from the source day when moving between days.")
        dest_idx = req.target_day_number - 1
        if not (0 <= dest_idx < len(plan.days)):
            raise ValueError(f"Invalid target_day_number {req.target_day_number}.")
        _assert_not_locked(target_day, req.place_id)
        moving_scored = next((a for a in morning + afternoon if a.place.place_id == req.place_id), None)
        if moving_scored is None:
            raise ValueError(f"Sightseeing stop {req.place_id!r} not found on Day {req.day_number}.")

        src_morning = [a for a in morning if a.place.place_id != req.place_id]
        src_afternoon = [a for a in afternoon if a.place.place_id != req.place_id]
        rebuilt_src = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=src_morning,
            afternoon_attrs=src_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            duration_overrides=_day_duration_overrides(target_day),
        )
        if rebuilt_src is None:
            raise ValueError(f"Could not repack Day {req.day_number} after moving stop.")
        rebuilt_src = _carry_stop_flags(rebuilt_src, target_day)

        dest_day = plan.days[dest_idx]
        d_morning, d_afternoon, d_lunch, d_dinner = _split_day_stops(dest_day)
        trial_dests = (
            [(d_morning, d_afternoon + [moving_scored]), (d_morning + [moving_scored], d_afternoon)]
            if moving_scored.place.best_time_of_day != BestTimeOfDay.MORNING
            else [(d_morning + [moving_scored], d_afternoon), (d_morning, d_afternoon + [moving_scored])]
        )
        rebuilt_dest = None
        dest_overrides = _day_duration_overrides(dest_day)
        for dm, da in trial_dests:
            rebuilt_dest = _simulate_day_schedule(
                day_number=req.target_day_number,
                stay=stay,
                morning_attrs=dm,
                afternoon_attrs=da,
                lunch=d_lunch,
                dinner=d_dinner,
                profile=profile,
                cfg=cfg,
                duration_overrides=dest_overrides,
            )
            if rebuilt_dest is not None:
                break
        if rebuilt_dest is None:
            raise ValueError(
                f"Moving '{moving_scored.place.name}' to Day {req.target_day_number} exceeds opening hours, pace, or daily budget."
            )
        rebuilt_dest = _carry_stop_flags(rebuilt_dest, dest_day)

        # Pack both mutated days cleanly
        step1 = _repack_single_day(plan, day_idx, rebuilt_src, cfg)
        return _repack_single_day(step1, dest_idx, rebuilt_dest, cfg)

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
                duration_overrides=_day_duration_overrides(target_day),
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
        day_overrides = _day_duration_overrides(target_day)
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=ordered_items[:split_at],
            afternoon_attrs=ordered_items[split_at:],
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            duration_overrides=day_overrides,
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
                    duration_overrides=day_overrides,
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
        # Preserve locked stops on each day by running regenerate logic per day with new_profile
        has_any_locks = any(
            s.locked and s.role == StopRole.ATTRACTION for d in plan.days for s in d.stops
        )
        if not has_any_locks:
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

        pace_cfg = cfg.pace_limits[new_profile.pace.value]
        new_days = []
        for orig_d in plan.days:
            d_m, d_a, d_l, d_din = _split_day_stops(orig_d)
            d_locked = {
                s.place.place_id
                for s in orig_d.stops
                if s.role == StopRole.ATTRACTION and s.locked
            }
            kept_m = [x for x in d_m if x.place.place_id in d_locked]
            kept_a = [x for x in d_a if x.place.place_id in d_locked]
            cap = max(len(kept_m) + len(kept_a), pace_cfg.max_attractions)
            for x in d_m:
                if x.place.place_id not in d_locked and len(kept_m) + len(kept_a) < cap:
                    kept_m.append(x)
            for x in d_a:
                if x.place.place_id not in d_locked and len(kept_m) + len(kept_a) < cap:
                    kept_a.append(x)

            rebuilt_d = None
            while True:
                candidate = _simulate_day_schedule(
                    day_number=orig_d.day_number,
                    stay=stay,
                    morning_attrs=kept_m,
                    afternoon_attrs=kept_a,
                    lunch=d_l,
                    dinner=d_din,
                    profile=new_profile,
                    cfg=cfg,
                    duration_overrides=_day_duration_overrides(orig_d),
                )
                within_count = (
                    (len(kept_m) + len(kept_a) <= pace_cfg.max_attractions)
                    or all(x.place.place_id in d_locked for x in kept_m + kept_a)
                )
                if (
                    candidate is not None
                    and candidate.active_minutes <= pace_cfg.max_active_min
                    and within_count
                ):
                    rebuilt_d = candidate
                    break
                unlocked_a = [i for i, x in enumerate(kept_a) if x.place.place_id not in d_locked]
                unlocked_m = [i for i, x in enumerate(kept_m) if x.place.place_id not in d_locked]
                if unlocked_a:
                    kept_a.pop(unlocked_a[-1])
                elif unlocked_m:
                    kept_m.pop(unlocked_m[-1])
                else:
                    rebuilt_d = candidate
                    break
            if rebuilt_d is not None:
                rebuilt_d = _carry_stop_flags(rebuilt_d, orig_d).model_copy(
                    update={"tips": orig_d.tips, "alternatives": orig_d.alternatives}
                )
                new_days.append(rebuilt_d)
            else:
                new_days.append(orig_d)

        updated_plan = plan.model_copy(
            update={
                "profile_used": new_profile,
                "days": new_days,
                "total_estimated_cost_inr": sum(d.estimated_total_inr for d in new_days),
                "total_distance_km": round(sum(d.total_distance_km for d in new_days), 2),
            }
        )
        validation = validate_plan(updated_plan, profile=new_profile, config=cfg)
        if not validation.passed:
            raise ValueError("; ".join(validation.violations))
        return updated_plan.model_copy(update={"validation": validation})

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

        day_overrides = _day_duration_overrides(target_day)
        rebuilt = _simulate_day_schedule(
            day_number=req.day_number,
            stay=stay,
            morning_attrs=new_morning,
            afternoon_attrs=new_afternoon,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            duration_overrides=day_overrides,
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
                duration_overrides=day_overrides,
            )
        if rebuilt is None:
            raise ValueError(f"Could not regenerate Day {req.day_number} within constraints.")
        rebuilt = _carry_stop_flags(rebuilt, target_day)
        return _repack_single_day(plan, day_idx, rebuilt, cfg)

    raise ValueError(f"Unsupported plan edit action: {req.action}")
