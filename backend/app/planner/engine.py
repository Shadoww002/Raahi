"""Deterministic, constraint-based itinerary planner (greedy + local search).

Same input profile + dataset always produces the identical TripPlan.
"""

from __future__ import annotations

from datetime import date, timedelta
import math

from app.config.city_loader import CityConfig
from app.config.planner_config import PaceLimitConfig, PlannerConfig, load_planner_config
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.models.place import BudgetTier, IndoorOutdoor, MobilityAccess, Place, PlaceCategory
from app.models.plan import (
    PlanDay,
    PlanValidationResult,
    RouteLeg,
    ScheduledStop,
    StopRole,
    TripPlan,
)
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    SeasonPref,
    TravelGroupType,
    TripProfileInput,
    VibeTag,
)
from app.models.recommendation import ScoredPlace
from app.planner.validator import validate_plan
from app.recommender.engine import _has_non_veg_signal, recommend_places
from app.services.routing import estimate_travel_leg, fetch_osrm_legs_batch, fetch_osrm_route_leg

_DEFAULT_ENTRY_ESTIMATE = {
    "fort_palace": 100,
    "museum": 100,
    "zoo_wildlife": 100,
    "art_gallery": 50,
    "monument": 50,
    "heritage_site": 100,
    "theme_park": 200,
}


_WEEKDAY_LABELS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _day_date_info(start_date: str, day_number: int) -> tuple[str, str, int | None]:
    if not start_date:
        return "", "", None
    try:
        d = date.fromisoformat(start_date) + timedelta(days=day_number - 1)
        return d.isoformat(), _WEEKDAY_LABELS[d.weekday()], d.weekday()
    except ValueError:
        return "", "", None


def _build_safety_alert(place: Place, arrival_min: int, profile: TripProfileInput) -> str:
    note = getattr(place, "safety_note", "") or ""
    if profile.safety_priority and arrival_min >= 1170 and not note:
        return "Evening visit — pre-book return cab/auto and stick to illuminated main roads."
    return note


def _min_to_hhmm(minutes: int) -> str:
    clamped = max(0, min(1439, minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


def _parse_hhmm_to_min(hhmm: str, fallback_min: int) -> int:
    if not hhmm or ":" not in hhmm:
        return fallback_min
    try:
        hh, mm = map(int, hhmm.split(":"))
        return max(0, min(1439, hh * 60 + mm))
    except ValueError:
        return fallback_min


def _open_close_minutes(place: Place) -> tuple[int, int]:
    open_m = _parse_hhmm_to_min(place.typical_open_time, 540)
    close_m = _parse_hhmm_to_min(place.typical_close_time, 1080)
    if close_m <= open_m:
        return 540, 1080
    return open_m, close_m


def _price_in_range(place: Place, budget_tier: BudgetTierPref) -> int:
    if place.price_min_inr is None or place.price_max_inr is None:
        return 0
    quantile = {
        BudgetTierPref.BUDGET: 0.25,
        BudgetTierPref.MID: 0.50,
        BudgetTierPref.LUXURY: 0.55,
    }[budget_tier]
    return int(round(place.price_min_inr + quantile * (place.price_max_inr - place.price_min_inr)))


def _estimate_stay_nightly(stay: Place, profile: TripProfileInput) -> int:
    per_unit = _price_in_range(stay, profile.budget_tier)
    if per_unit <= 0:
        tier_defaults = {
            "hostel": 500,
            "budget": 800,
            "mid": 1500,
            "heritage_haveli": 2400,
            "luxury": 4500,
        }
        per_unit = tier_defaults.get(stay.stay_tier or profile.budget_tier.value, 1200)
    if stay.stay_tier == "hostel":
        return per_unit * profile.group_size
    rooms = max(1, math.ceil(profile.group_size / 2))
    return per_unit * rooms


def _estimate_meal_cost(food: Place, profile: TripProfileInput) -> int:
    per_person = _price_in_range(food, profile.budget_tier)
    if per_person <= 0:
        per_person = 200 if profile.budget_tier == BudgetTierPref.BUDGET else 450
    return per_person * profile.group_size


def _estimate_entry_cost(place: Place, profile: TripProfileInput) -> int:
    if place.entry_fee_inr is not None:
        return place.entry_fee_inr * profile.group_size
    if place.budget_tier == BudgetTier.FREE:
        return 0
    if profile.budget_tier == BudgetTierPref.BUDGET:
        base = 50 if place.subcategory in _DEFAULT_ENTRY_ESTIMATE else 0
    else:
        base = _DEFAULT_ENTRY_ESTIMATE.get(place.subcategory, 0)
    return base * profile.group_size


def _effective_day_end(profile: TripProfileInput, pace_cfg: PaceLimitConfig, cfg: PlannerConfig) -> int:
    if VibeTag.NIGHTLIFE in profile.vibes:
        return max(pace_cfg.day_end_min, cfg.optimization.nightlife_day_end_min)
    return pace_cfg.day_end_min


def _best_time_match(place: Place, arrival_min: int) -> bool:
    tod = place.best_time_of_day.value
    if tod == "any":
        return False
    if tod == "morning" and arrival_min < 720:
        return True
    if tod == "afternoon" and 720 <= arrival_min < 1020:
        return True
    if tod in {"evening", "night"} and arrival_min >= 1020:
        return True
    return False


def _select_base_stay(
    places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    rec_cfg: RecommenderConfig,
    cfg: PlannerConfig,
    demo_mode: bool,
) -> ScoredPlace:
    stays = [p for p in places if p.category == PlaceCategory.STAY]
    if (
        profile.group_type == TravelGroupType.FAMILY
        or profile.has_seniors
        or profile.has_kids
    ):
        non_hostels = [p for p in stays if p.subcategory != "hostel"]
        if non_hostels:
            stays = non_hostels

    # On tight budget, ensure stay nightly cost leaves realistic room for meals & transit
    budget_cap = profile.daily_budget_inr * cfg.optimization.budget_soft_tolerance
    affordable = [
        p for p in stays if _estimate_stay_nightly(p, profile) <= 0.62 * budget_cap
    ]
    pool = affordable if affordable else sorted(
        stays, key=lambda p: (_estimate_stay_nightly(p, profile), -p.popularity_rank_score, p.place_id)
    )[:5]

    ranked, *_ = recommend_places(
        places=pool,
        profile=profile,
        city_cfg=city_cfg,
        category=PlaceCategory.STAY,
        demo_mode=demo_mode,
        limit=1,
        config=rec_cfg,
    )
    return ranked[0]


def _prepare_attraction_pool(
    places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    rec_cfg: RecommenderConfig,
    cfg: PlannerConfig,
    demo_mode: bool,
) -> list[ScoredPlace]:
    needs_easy = (
        profile.mobility == MobilityNeed.ACCESSIBLE
        or profile.has_seniors
        or profile.has_kids
    )
    candidates = [
        p
        for p in places
        if p.category == PlaceCategory.ATTRACTION
        and not (needs_easy and p.mobility_access == MobilityAccess.STEEP_CLIMB)
    ]

    # For very tight budgets, prefer low-fee / free attractions up front
    if profile.budget_tier == BudgetTierPref.BUDGET:
        candidates = [
            p
            for p in candidates
            if p.budget_tier != BudgetTier.LUXURY and p.subcategory != "theme_park"
        ]

    # Drop bare low-signal pins when plenty of well-documented sights exist
    rich_candidates = [p for p in candidates if p.popularity_rank_score >= 15]
    if len(rich_candidates) >= 25:
        candidates = rich_candidates

    # Keep spiritual temple count balanced unless the traveler explicitly asked for spiritual
    if VibeTag.SPIRITUAL not in profile.vibes:
        non_temples = [p for p in candidates if p.subcategory != "temple_spiritual"]
        top_temples = sorted(
            [p for p in candidates if p.subcategory == "temple_spiritual"],
            key=lambda p: (-p.popularity_rank_score, p.place_id),
        )[:3]
        if len(non_temples) >= 20:
            candidates = non_temples + top_temples

    # Rank ALL candidates first so distant must-see forts (Amber, Nahargarh, Jaigarh) are never truncated
    all_ranked, *_ = recommend_places(
        places=candidates,
        profile=profile,
        city_cfg=city_cfg,
        category=PlaceCategory.ATTRACTION,
        demo_mode=demo_mode,
        limit=len(candidates) or 1,
        config=rec_cfg,
    )
    must_sees = [sp for sp in all_ranked if getattr(sp.place, "is_must_see", False)]
    seen_ids = {sp.place.place_id for sp in must_sees}
    combined = must_sees + [sp for sp in all_ranked if sp.place.place_id not in seen_ids]
    return combined[: max(cfg.optimization.top_attraction_pool, len(must_sees))]


def _prepare_food_pool(
    places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    rec_cfg: RecommenderConfig,
    cfg: PlannerConfig,
    demo_mode: bool,
) -> list[ScoredPlace]:
    candidates = [p for p in places if p.category == PlaceCategory.FOOD]
    if profile.diet in {DietPreference.VEG, DietPreference.JAIN, DietPreference.VEGAN}:
        candidates = [p for p in candidates if not _has_non_veg_signal(p)]
    if profile.budget_tier == BudgetTierPref.BUDGET:
        budget_friendly = [p for p in candidates if p.budget_tier != BudgetTier.LUXURY]
        if budget_friendly:
            candidates = budget_friendly

    ranked, *_ = recommend_places(
        places=candidates,
        profile=profile,
        city_cfg=city_cfg,
        category=PlaceCategory.FOOD,
        demo_mode=demo_mode,
        limit=cfg.optimization.top_food_pool,
        config=rec_cfg,
    )
    return ranked


def _pick_meal_candidate(
    food_pool: list[ScoredPlace],
    used_food_ids: set[str],
    curr_place: Place,
    curr_dep_min: int,
    earliest_min: int,
    latest_min: int,
    duration_min: int,
    buffer_min: int,
    max_day_end: int,
    remaining_budget_inr: int,
    profile: TripProfileInput,
    cfg: PlannerConfig,
    is_dinner: bool = False,
) -> ScoredPlace | None:
    """Select best feasible meal stop near current location within meal window.

    For dinner, avoid sweet/snack stalls unless no full dining spot is available.
    """
    best: ScoredPlace | None = None
    best_util = -1e9

    passes = (
        (True, True),   # unused + full-meal
        (False, True),  # reuse + full-meal
        (True, False),  # unused + any category fallback
        (False, False), # reuse + any category fallback
    )
    for pass_unused, prefer_full_meal in passes:
        for cand in food_pool:
            p = cand.place
            if pass_unused and p.place_id in used_food_ids:
                continue
            if is_dinner and prefer_full_meal and p.subcategory == "sweets_snacks":
                continue
            cost = _estimate_meal_cost(p, profile)
            if cost > remaining_budget_inr:
                continue
            leg = estimate_travel_leg(
                curr_place.lat, curr_place.lon, p.lat, p.lon, cfg.routing
            )
            open_m, close_m = _open_close_minutes(p)
            raw_arr = curr_dep_min + leg.travel_min + buffer_min
            arr = max(raw_arr, open_m, earliest_min)
            if arr > latest_min:
                continue
            dep = arr + duration_min
            if dep > close_m or dep > max_day_end:
                continue
            full_bonus = 8.0 if (not is_dinner or p.subcategory != "sweets_snacks") else 0.0
            local_bonus = 6.0 if "local_favourite" in p.diet_tags else 0.0
            util = cand.score + full_bonus + local_bonus - cfg.optimization.meal_distance_penalty_per_min * leg.travel_min
            if util > best_util or (
                abs(util - best_util) < 1e-6 and best is not None and p.place_id < best.place.place_id
            ):
                best_util = util
                best = cand
        if best is not None:
            return best
    return None


def _simulate_day_schedule(
    day_number: int,
    stay: ScoredPlace,
    morning_attrs: list[ScoredPlace],
    afternoon_attrs: list[ScoredPlace],
    lunch: ScoredPlace | None,
    dinner: ScoredPlace | None,
    profile: TripProfileInput,
    cfg: PlannerConfig,
    day_start_override_min: int | None = None,
    duration_overrides: dict[str, int] | None = None,
    budget_cap_override: int | None = None,
) -> PlanDay | None:
    """Deterministically simulate full day schedule & check every hard constraint."""
    pace_cfg = cfg.pace_limits[profile.pace.value]
    max_day_end = _effective_day_end(profile, pace_cfg, cfg)
    budget_cap = (
        budget_cap_override
        if budget_cap_override is not None
        else round(profile.daily_budget_inr * cfg.optimization.budget_soft_tolerance)
    )
    date_iso, weekday_label, day_weekday = _day_date_info(profile.start_date, day_number)
    effective_start_min = (
        pace_cfg.day_start_min
        if day_start_override_min is None
        else min(1439, max(pace_cfg.day_start_min, day_start_override_min))
    )

    stay_place = stay.place
    stay_cost = _estimate_stay_nightly(stay_place, profile)

    stops: list[ScheduledStop] = [
        ScheduledStop(
            order_index=0,
            role=StopRole.STAY_START,
            place=stay_place,
            arrival_min=effective_start_min,
            departure_min=effective_start_min,
            arrival_time=_min_to_hhmm(effective_start_min),
            departure_time=_min_to_hhmm(effective_start_min),
            duration_min=0,
            open_min=0,
            close_min=1439,
            estimated_cost_inr=stay_cost,
            cost_is_estimate=stay_place.price_is_estimate,
            score=stay.score,
            why_this=stay.why_this,
        )
    ]

    legs: list[RouteLeg] = []
    curr_place = stay_place
    curr_dep = effective_start_min
    active_min = 0
    total_dist_km = 0.0
    total_travel_min = 0
    food_cost = 0
    entry_cost = 0

    sequence: list[tuple[StopRole, ScoredPlace]] = []
    for a in morning_attrs:
        sequence.append((StopRole.ATTRACTION, a))
    if lunch is not None:
        sequence.append((StopRole.LUNCH, lunch))
    for a in afternoon_attrs:
        sequence.append((StopRole.ATTRACTION, a))
    if dinner is not None:
        sequence.append((StopRole.DINNER, dinner))

    for role, item in sequence:
        p = item.place
        leg = estimate_travel_leg(curr_place.lat, curr_place.lon, p.lat, p.lon, cfg.routing)
        open_m, close_m = _open_close_minutes(p)
        raw_arr = curr_dep + leg.travel_min + pace_cfg.buffer_min

        if role == StopRole.LUNCH:
            dur = cfg.meal_windows.lunch_duration_min
            arr = max(raw_arr, open_m, cfg.meal_windows.lunch_earliest_min)
            if arr > cfg.meal_windows.lunch_latest_min:
                return None
            cost = _estimate_meal_cost(p, profile)
            food_cost += cost
        elif role == StopRole.DINNER:
            dur = cfg.meal_windows.dinner_duration_min
            arr = max(raw_arr, open_m, cfg.meal_windows.dinner_earliest_min)
            if arr > cfg.meal_windows.dinner_latest_min:
                return None
            cost = _estimate_meal_cost(p, profile)
            food_cost += cost
        else:
            closed_days = getattr(p, "closed_weekdays", []) or []
            if day_weekday is not None and day_weekday in closed_days:
                return None
            dur = (duration_overrides or {}).get(p.place_id) or p.estimated_duration_min or 60
            arr = max(raw_arr, open_m)
            if (arr - raw_arr) > cfg.optimization.max_early_wait_min:
                return None
            cost = _estimate_entry_cost(p, profile)
            entry_cost += cost

        dep = arr + dur
        if dep > close_m or dep > max_day_end:
            return None

        active_min += leg.travel_min + dur
        total_dist_km += leg.distance_km
        total_travel_min += leg.travel_min

        legs.append(
            RouteLeg(
                from_place_id=curr_place.place_id,
                to_place_id=p.place_id,
                from_name=curr_place.name,
                to_name=p.name,
                distance_km=leg.distance_km,
                travel_min=leg.travel_min,
                travel_source=leg.travel_source,
                travel_is_estimate=leg.travel_is_estimate,
                geometry_coords=leg.geometry_coords,
            )
        )
        stops.append(
            ScheduledStop(
                order_index=len(stops),
                role=role,
                place=p,
                arrival_min=arr,
                departure_min=dep,
                arrival_time=_min_to_hhmm(arr),
                departure_time=_min_to_hhmm(dep),
                duration_min=dur,
                open_min=open_m,
                close_min=close_m,
                estimated_cost_inr=cost,
                cost_is_estimate=p.price_is_estimate,
                score=item.score,
                why_this=item.why_this,
                safety_alert=_build_safety_alert(p, arr, profile),
            )
        )
        curr_place = p
        curr_dep = dep

    # Return leg back to base stay
    ret_leg = estimate_travel_leg(
        curr_place.lat, curr_place.lon, stay_place.lat, stay_place.lon, cfg.routing
    )
    ret_arr = min(1439, curr_dep + ret_leg.travel_min)
    total_dist_km = round(total_dist_km + ret_leg.distance_km, 2)
    total_travel_min += ret_leg.travel_min

    legs.append(
        RouteLeg(
            from_place_id=curr_place.place_id,
            to_place_id=stay_place.place_id,
            from_name=curr_place.name,
            to_name=stay_place.name,
            distance_km=ret_leg.distance_km,
            travel_min=ret_leg.travel_min,
            travel_source=ret_leg.travel_source,
            travel_is_estimate=ret_leg.travel_is_estimate,
            geometry_coords=ret_leg.geometry_coords,
        )
    )
    stops.append(
        ScheduledStop(
            order_index=len(stops),
            role=StopRole.STAY_END,
            place=stay_place,
            arrival_min=ret_arr,
            departure_min=ret_arr,
            arrival_time=_min_to_hhmm(ret_arr),
            departure_time=_min_to_hhmm(ret_arr),
            duration_min=0,
            open_min=0,
            close_min=1439,
            estimated_cost_inr=0,
            cost_is_estimate=stay_place.price_is_estimate,
            score=stay.score,
            why_this="Return to base stay",
        )
    )

    attrs_count = len(morning_attrs) + len(afternoon_attrs)
    if attrs_count > pace_cfg.max_attractions or active_min > pace_cfg.max_active_min:
        return None

    transport_cost = int(round(total_dist_km * cfg.routing.local_transport_inr_per_km))
    total_cost = stay_cost + food_cost + entry_cost + transport_cost
    if total_cost > budget_cap:
        return None

    zone_counts: dict[str, int] = {}
    for a in morning_attrs + afternoon_attrs:
        zone_counts[a.place.area] = zone_counts.get(a.place.area, 0) + 1
    zone_focus = (
        max(zone_counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
        if zone_counts
        else stay_place.area
    )

    return PlanDay(
        day_number=day_number,
        date_iso=date_iso,
        weekday_label=weekday_label,
        title=f"Day {day_number}: {zone_focus}",
        zone_focus=zone_focus,
        stops=stops,
        legs=legs,
        attractions_count=attrs_count,
        active_minutes=active_min,
        total_distance_km=total_dist_km,
        total_travel_min=total_travel_min,
        stay_cost_inr=stay_cost,
        food_cost_inr=food_cost,
        entry_cost_inr=entry_cost,
        transport_cost_inr=transport_cost,
        estimated_total_inr=total_cost,
    )


def _greedy_pick_attraction(
    attr_pool: list[ScoredPlace],
    used_attr_ids: set[str],
    day_subcategories: list[str],
    trip_subcategories: list[str],
    curr_place: Place,
    curr_dep_min: int,
    buffer_min: int,
    latest_depart_min: int,
    remaining_active_min: int,
    remaining_budget_inr: int,
    profile: TripProfileInput,
    cfg: PlannerConfig,
    day_weekday: int | None = None,
) -> ScoredPlace | None:
    best: ScoredPlace | None = None
    best_util = -1e9

    for cand in attr_pool:
        p = cand.place
        if p.place_id in used_attr_ids:
            continue
        if day_weekday is not None and day_weekday in (getattr(p, "closed_weekdays", []) or []):
            continue
        dur = p.estimated_duration_min or 60
        leg = estimate_travel_leg(curr_place.lat, curr_place.lon, p.lat, p.lon, cfg.routing)
        if leg.travel_min + dur > remaining_active_min:
            continue
        est_cost = _estimate_entry_cost(p, profile) + int(
            round(leg.distance_km * cfg.routing.local_transport_inr_per_km)
        )
        if est_cost > remaining_budget_inr:
            continue

        open_m, close_m = _open_close_minutes(p)
        raw_arr = curr_dep_min + leg.travel_min + buffer_min
        arr = max(raw_arr, open_m)
        if (arr - raw_arr) > cfg.optimization.max_early_wait_min:
            continue
        dep = arr + dur
        if dep > close_m or dep > latest_depart_min:
            continue

        tod_bonus = cfg.optimization.best_time_bonus if _best_time_match(p, arr) else 0.0
        must_see_bonus = 18.0 if getattr(p, "is_must_see", False) else 0.0
        evening_bonus = (
            14.0
            if (arr >= 930 and getattr(p, "is_evening_experience", False))
            else 0.0
        )
        heat_adjust = 0.0
        if profile.season == SeasonPref.SUMMER:
            if arr < 690 and p.indoor_outdoor != IndoorOutdoor.INDOOR:
                heat_adjust += 10.0
            elif 705 <= arr <= 930:
                heat_adjust += 12.0 if p.indoor_outdoor == IndoorOutdoor.INDOOR else -18.0

        day_repeat = day_subcategories.count(p.subcategory)
        trip_repeat = trip_subcategories.count(p.subcategory)
        div_penalty = (
            cfg.optimization.same_subcategory_day_penalty * day_repeat
            + cfg.optimization.same_subcategory_trip_penalty * trip_repeat
        )
        prom_bonus = cfg.optimization.prominence_tiebreak_weight * p.popularity_rank_score
        util = (
            cand.score
            + must_see_bonus
            + evening_bonus
            + heat_adjust
            + prom_bonus
            + tod_bonus
            - (cfg.optimization.distance_penalty_per_min * leg.travel_min)
            - div_penalty
        )
        if util > best_util or (
            abs(util - best_util) < 1e-6 and best is not None and p.place_id < best.place.place_id
        ):
            best_util = util
            best = cand

    return best


def _build_single_day_greedy(
    day_number: int,
    stay: ScoredPlace,
    attr_pool: list[ScoredPlace],
    food_pool: list[ScoredPlace],
    used_attr_ids: set[str],
    used_food_ids: set[str],
    trip_subcategories: list[str],
    profile: TripProfileInput,
    cfg: PlannerConfig,
    budget_cap_override: int | None = None,
) -> tuple[PlanDay, list[ScoredPlace], list[ScoredPlace], ScoredPlace | None, ScoredPlace | None]:
    pace_cfg = cfg.pace_limits[profile.pace.value]
    max_day_end = _effective_day_end(profile, pace_cfg, cfg)
    budget_cap = (
        budget_cap_override
        if budget_cap_override is not None
        else round(profile.daily_budget_inr * cfg.optimization.budget_soft_tolerance)
    )

    stay_cost = _estimate_stay_nightly(stay.place, profile)
    # Reserve minimal meal + return cushion so lunch and dinner ALWAYS fit inside budget & clock
    min_meal_reserve = 2 * min(
        (_estimate_meal_cost(f.place, profile) for f in food_pool[:10]),
        default=250 * profile.group_size,
    )
    curr_place = stay.place
    curr_dep = pace_cfg.day_start_min
    used_active = 0
    spent_attr_cost = 0

    morning_attrs: list[ScoredPlace] = []
    afternoon_attrs: list[ScoredPlace] = []
    day_subcategories: list[str] = []
    _date_iso, _weekday_label, day_weekday = _day_date_info(profile.start_date, day_number)

    # Morning attractions before Lunch window (leave transit margin so lunch is reachable)
    morning_target = max(1, pace_cfg.max_attractions // 2)
    while len(morning_attrs) < morning_target:
        # Leave space for lunch + dinner duration + transit
        reserved_active = cfg.meal_windows.lunch_duration_min + cfg.meal_windows.dinner_duration_min + 45
        rem_active = pace_cfg.max_active_min - used_active - reserved_active
        rem_budget = budget_cap - stay_cost - spent_attr_cost - min_meal_reserve - 100
        if rem_active <= 40 or rem_budget < 0:
            break

        picked = _greedy_pick_attraction(
            attr_pool=attr_pool,
            used_attr_ids=used_attr_ids,
            day_subcategories=day_subcategories,
            trip_subcategories=trip_subcategories,
            curr_place=curr_place,
            curr_dep_min=curr_dep,
            buffer_min=pace_cfg.buffer_min,
            latest_depart_min=cfg.meal_windows.lunch_latest_min - 45,
            remaining_active_min=rem_active,
            remaining_budget_inr=rem_budget,
            profile=profile,
            cfg=cfg,
            day_weekday=day_weekday,
        )
        if picked is None:
            break

        leg = estimate_travel_leg(
            curr_place.lat, curr_place.lon, picked.place.lat, picked.place.lon, cfg.routing
        )
        open_m, _ = _open_close_minutes(picked.place)
        dur = picked.place.estimated_duration_min or 60
        arr = max(curr_dep + leg.travel_min + pace_cfg.buffer_min, open_m)
        curr_dep = arr + dur
        curr_place = picked.place
        used_active += leg.travel_min + dur
        spent_attr_cost += _estimate_entry_cost(picked.place, profile) + int(
            round(leg.distance_km * cfg.routing.local_transport_inr_per_km)
        )
        used_attr_ids.add(picked.place.place_id)
        day_subcategories.append(picked.place.subcategory)
        trip_subcategories.append(picked.place.subcategory)
        morning_attrs.append(picked)

    def _resolve_lunch_anchor() -> tuple[Place, int, int]:
        if not morning_attrs:
            return stay.place, pace_cfg.day_start_min, 0
        last_p = morning_attrs[-1].place
        return last_p, curr_dep, spent_attr_cost

    # Lunch slot (backtrack morning if arrival time or budget prevented finding any lunch)
    lunch: ScoredPlace | None = None
    while True:
        anchor_p, anchor_dep, cur_spent = _resolve_lunch_anchor()
        lunch = _pick_meal_candidate(
            food_pool=food_pool,
            used_food_ids=used_food_ids,
            curr_place=anchor_p,
            curr_dep_min=anchor_dep,
            earliest_min=cfg.meal_windows.lunch_earliest_min,
            latest_min=cfg.meal_windows.lunch_latest_min,
            duration_min=cfg.meal_windows.lunch_duration_min,
            buffer_min=pace_cfg.buffer_min,
            max_day_end=max_day_end - 90,
            remaining_budget_inr=max(0, budget_cap - stay_cost - cur_spent - (min_meal_reserve // 2)),
            profile=profile,
            cfg=cfg,
            is_dinner=False,
        )
        if lunch is not None or not morning_attrs:
            break
        popped = morning_attrs.pop()
        used_attr_ids.discard(popped.place.place_id)
        # Recompute anchor timing & spent cost accurately
        curr_place = stay.place
        curr_dep = pace_cfg.day_start_min
        used_active = 0
        spent_attr_cost = 0
        for ma in morning_attrs:
            leg_m = estimate_travel_leg(curr_place.lat, curr_place.lon, ma.place.lat, ma.place.lon, cfg.routing)
            open_m, _ = _open_close_minutes(ma.place)
            dur_m = ma.place.estimated_duration_min or 60
            arr_m = max(curr_dep + leg_m.travel_min + pace_cfg.buffer_min, open_m)
            curr_dep = arr_m + dur_m
            curr_place = ma.place
            used_active += leg_m.travel_min + dur_m
            spent_attr_cost += _estimate_entry_cost(ma.place, profile) + int(
                round(leg_m.distance_km * cfg.routing.local_transport_inr_per_km)
            )
    if lunch is not None:
        leg_l = estimate_travel_leg(
            curr_place.lat, curr_place.lon, lunch.place.lat, lunch.place.lon, cfg.routing
        )
        open_l, _ = _open_close_minutes(lunch.place)
        arr_l = max(
            curr_dep + leg_l.travel_min + pace_cfg.buffer_min,
            open_l,
            cfg.meal_windows.lunch_earliest_min,
        )
        curr_dep = arr_l + cfg.meal_windows.lunch_duration_min
        curr_place = lunch.place
        used_active += leg_l.travel_min + cfg.meal_windows.lunch_duration_min
        spent_attr_cost += _estimate_meal_cost(lunch.place, profile) + int(
            round(leg_l.distance_km * cfg.routing.local_transport_inr_per_km)
        )
        used_food_ids.add(lunch.place.place_id)

    # Afternoon / evening attractions before Dinner
    while len(morning_attrs) + len(afternoon_attrs) < pace_cfg.max_attractions:
        reserved_active = cfg.meal_windows.dinner_duration_min + 35
        rem_active = pace_cfg.max_active_min - used_active - reserved_active
        rem_budget = budget_cap - stay_cost - spent_attr_cost - (min_meal_reserve // 2) - 80
        if rem_active <= 40 or rem_budget < 0:
            break

        picked = _greedy_pick_attraction(
            attr_pool=attr_pool,
            used_attr_ids=used_attr_ids,
            day_subcategories=day_subcategories,
            trip_subcategories=trip_subcategories,
            curr_place=curr_place,
            curr_dep_min=curr_dep,
            buffer_min=pace_cfg.buffer_min,
            latest_depart_min=min(max_day_end - cfg.meal_windows.dinner_duration_min - 25, cfg.meal_windows.dinner_latest_min - 35),
            remaining_active_min=rem_active,
            remaining_budget_inr=rem_budget,
            profile=profile,
            cfg=cfg,
            day_weekday=day_weekday,
        )
        if picked is None:
            break

        leg = estimate_travel_leg(
            curr_place.lat, curr_place.lon, picked.place.lat, picked.place.lon, cfg.routing
        )
        open_m, _ = _open_close_minutes(picked.place)
        dur = picked.place.estimated_duration_min or 60
        arr = max(curr_dep + leg.travel_min + pace_cfg.buffer_min, open_m)
        # Ensure dinner can still fit after this stop before committing
        tentative_dep = arr + dur
        if tentative_dep + cfg.meal_windows.dinner_duration_min + 25 > max_day_end:
            break
        curr_dep = tentative_dep
        curr_place = picked.place
        used_active += leg.travel_min + dur
        spent_attr_cost += _estimate_entry_cost(picked.place, profile) + int(
            round(leg.distance_km * cfg.routing.local_transport_inr_per_km)
        )
        used_attr_ids.add(picked.place.place_id)
        day_subcategories.append(picked.place.subcategory)
        trip_subcategories.append(picked.place.subcategory)
        afternoon_attrs.append(picked)

    # Dinner slot (prefer proper restaurant/cafe over sweet stalls)
    dinner = _pick_meal_candidate(
        food_pool=food_pool,
        used_food_ids=used_food_ids,
        curr_place=curr_place,
        curr_dep_min=curr_dep,
        earliest_min=cfg.meal_windows.dinner_earliest_min,
        latest_min=cfg.meal_windows.dinner_latest_min,
        duration_min=cfg.meal_windows.dinner_duration_min,
        buffer_min=pace_cfg.buffer_min,
        max_day_end=max_day_end,
        remaining_budget_inr=max(0, budget_cap - stay_cost - spent_attr_cost),
        profile=profile,
        cfg=cfg,
        is_dinner=True,
    )
    if dinner is not None:
        used_food_ids.add(dinner.place.place_id)

    day_plan = _simulate_day_schedule(
        day_number=day_number,
        stay=stay,
        morning_attrs=morning_attrs,
        afternoon_attrs=afternoon_attrs,
        lunch=lunch,
        dinner=dinner,
        profile=profile,
        cfg=cfg,
        budget_cap_override=budget_cap,
    )

    # Safety backtrack if final return transport slightly exceeded budget_cap or active cap
    while day_plan is None and afternoon_attrs:
        dropped = afternoon_attrs.pop()
        used_attr_ids.discard(dropped.place.place_id)
        day_plan = _simulate_day_schedule(
            day_number=day_number,
            stay=stay,
            morning_attrs=morning_attrs,
            afternoon_attrs=afternoon_attrs,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            budget_cap_override=budget_cap,
        )

    while day_plan is None and len(morning_attrs) > 1:
        dropped = morning_attrs.pop()
        used_attr_ids.discard(dropped.place.place_id)
        day_plan = _simulate_day_schedule(
            day_number=day_number,
            stay=stay,
            morning_attrs=morning_attrs,
            afternoon_attrs=afternoon_attrs,
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            budget_cap_override=budget_cap,
        )

    if day_plan is None:
        for dropped in morning_attrs + afternoon_attrs:
            used_attr_ids.discard(dropped.place.place_id)
        morning_attrs = []
        afternoon_attrs = []
        if lunch is None and food_pool:
            lunch = _pick_meal_candidate(
                food_pool=food_pool,
                used_food_ids=set(),
                curr_place=stay.place,
                curr_dep_min=pace_cfg.day_start_min,
                earliest_min=cfg.meal_windows.lunch_earliest_min,
                latest_min=cfg.meal_windows.lunch_latest_min,
                duration_min=cfg.meal_windows.lunch_duration_min,
                buffer_min=pace_cfg.buffer_min,
                max_day_end=max_day_end,
                remaining_budget_inr=budget_cap,
                profile=profile,
                cfg=cfg,
                is_dinner=False,
            )
        if dinner is None and food_pool:
            dinner = _pick_meal_candidate(
                food_pool=food_pool,
                used_food_ids={lunch.place.place_id} if lunch else set(),
                curr_place=lunch.place if lunch else stay.place,
                curr_dep_min=cfg.meal_windows.lunch_latest_min + 45,
                earliest_min=cfg.meal_windows.dinner_earliest_min,
                latest_min=cfg.meal_windows.dinner_latest_min,
                duration_min=cfg.meal_windows.dinner_duration_min,
                buffer_min=pace_cfg.buffer_min,
                max_day_end=max_day_end,
                remaining_budget_inr=budget_cap,
                profile=profile,
                cfg=cfg,
                is_dinner=True,
            )
        day_plan = _simulate_day_schedule(
            day_number=day_number,
            stay=stay,
            morning_attrs=[],
            afternoon_attrs=[],
            lunch=lunch,
            dinner=dinner,
            profile=profile,
            cfg=cfg,
            budget_cap_override=budget_cap,
        )
        if day_plan is None:
            raise ValueError(
                f"Unable to build feasible Day {day_number} within ₹{profile.daily_budget_inr}/day budget."
            )

    return day_plan, morning_attrs, afternoon_attrs, lunch, dinner


def _local_search_optimize(
    day_states: list[tuple[PlanDay, list[ScoredPlace], list[ScoredPlace], ScoredPlace | None, ScoredPlace | None]],
    stay: ScoredPlace,
    profile: TripProfileInput,
    cfg: PlannerConfig,
) -> tuple[list[PlanDay], int]:
    """Deterministic intra-day 2-opt swaps and cross-day swaps reducing route travel."""
    swaps_applied = 0
    states = list(day_states)

    # 1. Within-day attraction reordering (swapping morning/afternoon pairs)
    for idx, (day_plan, m_attrs, a_attrs, lunch, dinner) in enumerate(states):
        combined = m_attrs + a_attrs
        if len(combined) < 2:
            continue
        split_at = len(m_attrs)
        improved = True
        while improved:
            improved = False
            best_dist = day_plan.total_distance_km
            best_combo = combined
            best_day = day_plan
            for i in range(len(combined)):
                for j in range(i + 1, len(combined)):
                    trial = list(combined)
                    trial[i], trial[j] = trial[j], trial[i]
                    candidate_day = _simulate_day_schedule(
                        day_number=day_plan.day_number,
                        stay=stay,
                        morning_attrs=trial[:split_at],
                        afternoon_attrs=trial[split_at:],
                        lunch=lunch,
                        dinner=dinner,
                        profile=profile,
                        cfg=cfg,
                    )
                    if candidate_day is not None and candidate_day.total_distance_km < best_dist - 0.15:
                        best_dist = candidate_day.total_distance_km
                        best_combo = trial
                        best_day = candidate_day
                        improved = True
            if improved:
                combined = best_combo
                day_plan = best_day
                m_attrs = combined[:split_at]
                a_attrs = combined[split_at:]
                swaps_applied += 1
        states[idx] = (day_plan, m_attrs, a_attrs, lunch, dinner)

    # 2. Cross-day pairwise attraction swaps
    for d1 in range(len(states)):
        for d2 in range(d1 + 1, len(states)):
            dp1, m1, a1, l1, dn1 = states[d1]
            dp2, m2, a2, l2, dn2 = states[d2]
            c1 = m1 + a1
            c2 = m2 + a2
            s1, s2 = len(m1), len(m2)
            for i in range(len(c1)):
                for j in range(len(c2)):
                    t1 = list(c1)
                    t2 = list(c2)
                    t1[i], t2[j] = t2[j], t1[i]
                    cand1 = _simulate_day_schedule(
                        dp1.day_number, stay, t1[:s1], t1[s1:], l1, dn1, profile, cfg
                    )
                    if cand1 is None:
                        continue
                    cand2 = _simulate_day_schedule(
                        dp2.day_number, stay, t2[:s2], t2[s2:], l2, dn2, profile, cfg
                    )
                    if cand2 is None:
                        continue
                    if cand1.total_distance_km + cand2.total_distance_km < (
                        dp1.total_distance_km + dp2.total_distance_km - 0.30
                    ):
                        states[d1] = (cand1, t1[:s1], t1[s1:], l1, dn1)
                        states[d2] = (cand2, t2[:s2], t2[s2:], l2, dn2)
                        dp1, m1, a1, l1, dn1 = states[d1]
                        dp2, m2, a2, l2, dn2 = states[d2]
                        c1 = m1 + a1
                        c2 = m2 + a2
                        swaps_applied += 1

    return [s[0] for s in states], swaps_applied


def _attach_tips_and_alternatives(
    days: list[PlanDay],
    all_places: list[Place],
    attr_pool: list[ScoredPlace],
    used_attr_ids: set[str],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    rec_cfg: RecommenderConfig,
    demo_mode: bool,
) -> list[PlanDay]:
    tips = [p for p in all_places if p.category == PlaceCategory.TIP]
    ranked_tips, *_ = recommend_places(
        places=tips,
        profile=profile,
        city_cfg=city_cfg,
        category=PlaceCategory.TIP,
        demo_mode=demo_mode,
        limit=len(tips) or 1,
        config=rec_cfg,
    )
    unused_attrs = [a.place for a in attr_pool if a.place.place_id not in used_attr_ids]

    updated: list[PlanDay] = []
    for idx, day in enumerate(days):
        day_tips: list[Place] = []
        if ranked_tips:
            # Prefer a tip matching day's zone first, then rotate deterministically
            zone_tips = [t.place for t in ranked_tips if t.place.area == day.zone_focus]
            primary = zone_tips[0] if zone_tips else ranked_tips[idx % len(ranked_tips)].place
            secondary = ranked_tips[(idx + 1) % len(ranked_tips)].place
            day_tips = [primary] if primary.place_id == secondary.place_id else [primary, secondary]

        alts = unused_attrs[idx * 3 : (idx + 1) * 3]
        updated.append(day.model_copy(update={"tips": day_tips, "alternatives": alts}))
    return updated


def _enrich_days_with_osrm(days: list[PlanDay], cfg: PlannerConfig) -> tuple[list[PlanDay], str]:
    """Upgrade all leg geometries & durations concurrently via OSRM and keep totals & STAY_END valid."""
    coords_pairs: list[tuple[float, float, float, float]] = []
    leg_index_map: list[tuple[int, int]] = []
    for d_idx, day in enumerate(days):
        for l_idx in range(len(day.legs)):
            s_from = day.stops[l_idx]
            s_to = day.stops[l_idx + 1]
            coords_pairs.append((s_from.place.lat, s_from.place.lon, s_to.place.lat, s_to.place.lon))
            leg_index_map.append((d_idx, l_idx))

    results = fetch_osrm_legs_batch(coords_pairs, cfg.routing)
    results_by_key = {k: res for k, res in zip(leg_index_map, results)}

    enriched: list[PlanDay] = []
    used_osrm = False

    for d_idx, day in enumerate(days):
        new_legs: list[RouteLeg] = []
        new_stops = list(day.stops)
        total_dist_km = 0.0
        total_travel_min = 0

        for l_idx, leg in enumerate(day.legs):
            s_from = new_stops[l_idx]
            s_to = new_stops[l_idx + 1]
            osrm_leg = results_by_key[(d_idx, l_idx)]
            if osrm_leg.travel_source == "osrm":
                used_osrm = True
                if s_to.role == StopRole.STAY_END:
                    safe_travel_min = osrm_leg.travel_min
                    new_ret_arr = min(1439, max(s_to.arrival_min, s_from.departure_min + safe_travel_min))
                    new_stops[l_idx + 1] = s_to.model_copy(
                        update={
                            "arrival_min": new_ret_arr,
                            "departure_min": new_ret_arr,
                            "arrival_time": _min_to_hhmm(new_ret_arr),
                            "departure_time": _min_to_hhmm(new_ret_arr),
                        }
                    )
                else:
                    safe_travel_min = min(
                        osrm_leg.travel_min,
                        max(cfg.routing.min_leg_minutes, s_to.arrival_min - s_from.departure_min),
                    )
                updated_leg = leg.model_copy(
                    update={
                        "distance_km": osrm_leg.distance_km,
                        "travel_min": safe_travel_min,
                        "travel_source": "osrm",
                        "travel_is_estimate": False,
                        "geometry_coords": osrm_leg.geometry_coords,
                    }
                )
            else:
                updated_leg = leg
            new_legs.append(updated_leg)
            total_dist_km += updated_leg.distance_km
            total_travel_min += updated_leg.travel_min

        total_dist_km = round(total_dist_km, 2)
        new_transport_inr = int(round(total_dist_km * cfg.routing.local_transport_inr_per_km))
        new_total_inr = day.stay_cost_inr + day.food_cost_inr + day.entry_cost_inr + new_transport_inr
        enriched.append(
            day.model_copy(
                update={
                    "stops": new_stops,
                    "legs": new_legs,
                    "total_distance_km": total_dist_km,
                    "total_travel_min": total_travel_min,
                    "transport_cost_inr": new_transport_inr,
                    "estimated_total_inr": new_total_inr,
                }
            )
        )

    return enriched, ("osrm" if used_osrm else "haversine_estimate")


def generate_itinerary(
    places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    *,
    demo_mode: bool = False,
    use_osrm: bool = False,
    planner_cfg: PlannerConfig | None = None,
    rec_cfg: RecommenderConfig | None = None,
) -> TripPlan:
    """Generate and validate a deterministic multi-day Jaipur itinerary."""
    cfg = planner_cfg or load_planner_config()
    r_cfg = rec_cfg or load_recommender_config()

    base_stay = _select_base_stay(places, profile, city_cfg, r_cfg, cfg, demo_mode)
    attr_pool = _prepare_attraction_pool(places, profile, city_cfg, r_cfg, cfg, demo_mode)
    food_pool = _prepare_food_pool(places, profile, city_cfg, r_cfg, cfg, demo_mode)

    used_attr_ids: set[str] = set()
    used_food_ids: set[str] = set()
    trip_subcategories: list[str] = []
    day_states = []
    budget_relaxed_note: str | None = None
    effective_budget_cap: int | None = None

    try:
        for d in range(1, profile.duration_days + 1):
            state = _build_single_day_greedy(
                day_number=d,
                stay=base_stay,
                attr_pool=attr_pool,
                food_pool=food_pool,
                used_attr_ids=used_attr_ids,
                used_food_ids=used_food_ids,
                trip_subcategories=trip_subcategories,
                profile=profile,
                cfg=cfg,
            )
            day_states.append(state)
    except ValueError:
        # User specified a daily budget below minimum local stay+meal costs for this group:
        # switch to the most affordable compatible base stay and expand cap cleanly so /plan, /map,
        # and /budget render an actionable lowest-cost plan with an honest budget-stretch notice.
        stays_all = [p for p in places if p.category == PlaceCategory.STAY]
        if (
            profile.group_type == TravelGroupType.FAMILY
            or profile.has_seniors
            or profile.has_kids
        ):
            stays_all = [p for p in stays_all if p.subcategory != "hostel"] or stays_all
        if stays_all:
            cheapest_stay = min(
                stays_all,
                key=lambda p: (_estimate_stay_nightly(p, profile), -p.popularity_rank_score, p.place_id),
            )
            ranked_cheap, *_ = recommend_places(
                places=[cheapest_stay],
                profile=profile,
                city_cfg=city_cfg,
                category=PlaceCategory.STAY,
                demo_mode=demo_mode,
                limit=1,
                config=r_cfg,
            )
            if ranked_cheap:
                base_stay = ranked_cheap[0]

        min_stay = _estimate_stay_nightly(base_stay.place, profile)
        min_meals = 2 * min(
            (_estimate_meal_cost(f.place, profile) for f in food_pool[:10]),
            default=200 * profile.group_size,
        )
        effective_budget_cap = max(
            round(profile.daily_budget_inr * cfg.optimization.budget_soft_tolerance),
            min_stay + min_meals + 600,
        )
        used_attr_ids = set()
        used_food_ids = set()
        trip_subcategories = []
        day_states = []
        for d in range(1, profile.duration_days + 1):
            state = _build_single_day_greedy(
                day_number=d,
                stay=base_stay,
                attr_pool=attr_pool,
                food_pool=food_pool,
                used_attr_ids=used_attr_ids,
                used_food_ids=used_food_ids,
                trip_subcategories=trip_subcategories,
                profile=profile,
                cfg=cfg,
                budget_cap_override=effective_budget_cap,
            )
            day_states.append(state)
        budget_relaxed_note = (
            f"Budget stretch alert: minimum local stay + meals for {profile.group_size} traveler(s) "
            f"(~₹{min_stay + min_meals:,}/day) exceeds your ₹{profile.daily_budget_inr:,}/day cap; "
            "scheduled lowest-cost feasible stops."
        )

    days, swaps_applied = (
        ([s[0] for s in day_states], 0)
        if effective_budget_cap is not None
        else _local_search_optimize(day_states, base_stay, profile, cfg)
    )

    # Recompute exact used attraction IDs after local search
    final_used_attrs = {
        s.place.place_id
        for d in days
        for s in d.stops
        if s.role == StopRole.ATTRACTION
    }
    days = _attach_tips_and_alternatives(
        days=days,
        all_places=places,
        attr_pool=attr_pool,
        used_attr_ids=final_used_attrs,
        profile=profile,
        city_cfg=city_cfg,
        rec_cfg=r_cfg,
        demo_mode=demo_mode,
    )

    routing_mode = "haversine_estimate"
    if use_osrm:
        days, routing_mode = _enrich_days_with_osrm(days, cfg)

    stay_nightly = _estimate_stay_nightly(base_stay.place, profile)
    total_cost = sum(d.estimated_total_inr for d in days)
    total_dist = round(sum(d.total_distance_km for d in days), 2)

    must_see_included = sum(
        1
        for d in days
        for s in d.stops
        if s.role == StopRole.ATTRACTION and getattr(s.place, "is_must_see", False)
    )
    quality_notes: list[str] = [
        f"Includes {must_see_included} signature must-see landmark(s) balanced across your itinerary."
    ]
    if profile.season == SeasonPref.SUMMER:
        quality_notes.append("Heat-smart timing: outdoor forts prioritized in morning/sunset hours.")
    if profile.start_date:
        quality_notes.append("Dated schedule checked against known OSM weekday closure tags.")
    if budget_relaxed_note:
        quality_notes.insert(0, budget_relaxed_note)

    draft_plan = TripPlan(
        city_id=city_cfg.city_id,
        profile_used=profile,
        base_stay=base_stay.place,
        stay_nightly_inr=stay_nightly,
        stay_why_this=base_stay.why_this,
        days=days,
        total_estimated_cost_inr=total_cost,
        total_distance_km=total_dist,
        demo_mode=demo_mode,
        routing_mode=routing_mode,
        local_search_swaps_applied=swaps_applied,
        quality_notes=quality_notes,
        validation=PlanValidationResult(passed=True, checks_run=[]),
    )
    validation = validate_plan(draft_plan, profile=profile, config=cfg)
    return draft_plan.model_copy(update={"validation": validation})


def swap_attraction_in_plan(
    plan: TripPlan,
    day_number: int,
    old_place_id: str,
    new_place: Place,
    all_places: list[Place],
    city_cfg: CityConfig,
    planner_cfg: PlannerConfig | None = None,
    rec_cfg: RecommenderConfig | None = None,
) -> TripPlan:
    """Replace one attraction in a day, re-simulate times/budget, and re-validate."""
    cfg = planner_cfg or load_planner_config()
    r_cfg = rec_cfg or load_recommender_config()

    day_idx = day_number - 1
    if not (0 <= day_idx < len(plan.days)):
        raise ValueError(f"Invalid day_number {day_number}")

    target_day = plan.days[day_idx]
    profile = plan.profile_used

    stay_scored = ScoredPlace(
        place=plan.base_stay,
        score=80.0,
        base_score=80.0,
        distance_km=0.0,
        factors=[],
        why_this=plan.stay_why_this,
    )

    new_scored, *_ = recommend_places(
        places=[new_place],
        profile=profile,
        city_cfg=city_cfg,
        demo_mode=plan.demo_mode,
        limit=1,
        config=r_cfg,
    )
    replacement = new_scored[0]

    lunch_stop = next((s for s in target_day.stops if s.role == StopRole.LUNCH), None)
    dinner_stop = next((s for s in target_day.stops if s.role == StopRole.DINNER), None)

    def _to_scored(s: ScheduledStop) -> ScoredPlace:
        return ScoredPlace(
            place=s.place,
            score=s.score,
            base_score=s.score,
            distance_km=0.0,
            factors=[],
            why_this=s.why_this,
        )

    morning_attrs: list[ScoredPlace] = []
    afternoon_attrs: list[ScoredPlace] = []
    seen_lunch = False
    replaced = False

    for s in target_day.stops:
        if s.role == StopRole.LUNCH:
            seen_lunch = True
            continue
        if s.role == StopRole.ATTRACTION:
            item = replacement if s.place.place_id == old_place_id else _to_scored(s)
            if s.place.place_id == old_place_id:
                replaced = True
            if seen_lunch:
                afternoon_attrs.append(item)
            else:
                morning_attrs.append(item)

    if not replaced:
        raise ValueError(f"Stop {old_place_id!r} not found on Day {day_number}")

    rebuilt = _simulate_day_schedule(
        day_number=day_number,
        stay=stay_scored,
        morning_attrs=morning_attrs,
        afternoon_attrs=afternoon_attrs,
        lunch=_to_scored(lunch_stop) if lunch_stop else None,
        dinner=_to_scored(dinner_stop) if dinner_stop else None,
        profile=profile,
        cfg=cfg,
    )
    if rebuilt is None:
        raise ValueError(
            f"Swapping in '{new_place.name}' violates opening hours, energy limit, or budget on Day {day_number}."
        )

    old_place_obj = next(s.place for s in target_day.stops if s.place.place_id == old_place_id)
    new_alts = [old_place_obj] + [a for a in target_day.alternatives if a.place_id != new_place.place_id]
    rebuilt = rebuilt.model_copy(update={"tips": target_day.tips, "alternatives": new_alts[:4]})

    new_days = list(plan.days)
    new_days[day_idx] = rebuilt
    updated = plan.model_copy(
        update={
            "days": new_days,
            "total_estimated_cost_inr": sum(d.estimated_total_inr for d in new_days),
            "total_distance_km": round(sum(d.total_distance_km for d in new_days), 2),
        }
    )
    validation = validate_plan(updated, profile=profile, config=cfg)
    return updated.model_copy(update={"validation": validation})
