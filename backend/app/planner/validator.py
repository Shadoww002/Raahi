"""Independent constraint-based itinerary validator.

Checks every hard invariant on a TripPlan (opening hours, travel gaps,
energy limits, daily budget, meal slots, group/mobility & diet safety).
Used both in automated tests across 20+ profiles and on live API responses.
"""

from __future__ import annotations

from datetime import date

from app.config.planner_config import PlannerConfig, load_planner_config
from app.models.place import MobilityAccess, PlaceCategory
from app.models.plan import PlanValidationResult, StopRole, TripPlan
from app.models.profile import (
    DietPreference,
    MobilityNeed,
    TravelGroupType,
    TripProfileInput,
    VibeTag,
)
from app.recommender.engine import _has_non_veg_signal


def validate_plan(
    plan: TripPlan,
    profile: TripProfileInput | None = None,
    config: PlannerConfig | None = None,
) -> PlanValidationResult:
    """Validate all hard itinerary constraints on a generated TripPlan."""
    cfg = config or load_planner_config()
    prof = profile or plan.profile_used
    pace_cfg = cfg.pace_limits[prof.pace.value]
    max_day_end = (
        max(pace_cfg.day_end_min, cfg.optimization.nightlife_day_end_min)
        if VibeTag.NIGHTLIFE in prof.vibes
        else pace_cfg.day_end_min
    )

    checks_run = [
        "day_count_matches_duration",
        "no_duplicate_attractions",
        "opening_hours_respected",
        "chronological_travel_gaps",
        "leg_distance_duration_consistency",
        "daily_attraction_cap",
        "daily_active_energy_cap",
        "meal_slots_present",
        "group_mobility_diet_safety",
        "daily_budget_respected",
    ]
    violations: list[str] = []
    warnings: list[str] = []

    # 1. Day count
    if len(plan.days) != prof.duration_days:
        violations.append(
            f"Expected {prof.duration_days} days, got {len(plan.days)}."
        )

    # 2. Stay safety for family/seniors/kids
    needs_easy = (
        prof.mobility == MobilityNeed.ACCESSIBLE
        or prof.has_seniors
        or prof.has_kids
    )
    if (
        (prof.group_type == TravelGroupType.FAMILY or prof.has_seniors or prof.has_kids)
        and plan.base_stay.subcategory == "hostel"
    ):
        violations.append(
            f"Base stay {plan.base_stay.name!r} is a hostel, unsuitable for family/seniors/kids."
        )

    seen_attractions: set[str] = set()
    budget_cap = round(prof.daily_budget_inr * cfg.optimization.budget_soft_tolerance)

    for day in plan.days:
        day_weekday: int | None = None
        if getattr(day, "date_iso", ""):
            try:
                day_weekday = date.fromisoformat(day.date_iso).weekday()
            except ValueError:
                day_weekday = None

        if len(day.stops) < 2:
            violations.append(f"Day {day.day_number}: has fewer than 2 stops.")
            continue

        if len(day.legs) != len(day.stops) - 1:
            violations.append(
                f"Day {day.day_number}: expected {len(day.stops) - 1} route legs, got {len(day.legs)}."
            )

        roles_seen = {s.role for s in day.stops}
        # 8. Meal slots
        if StopRole.LUNCH not in roles_seen:
            violations.append(f"Day {day.day_number}: missing Lunch meal slot.")
        if StopRole.DINNER not in roles_seen:
            violations.append(f"Day {day.day_number}: missing Dinner meal slot.")

        # 6 & 7. Pace / energy caps
        if day.attractions_count > pace_cfg.max_attractions:
            violations.append(
                f"Day {day.day_number}: {day.attractions_count} attractions exceeds {prof.pace.value} cap {pace_cfg.max_attractions}."
            )
        if day.active_minutes > pace_cfg.max_active_min:
            violations.append(
                f"Day {day.day_number}: {day.active_minutes} active min exceeds cap {pace_cfg.max_active_min}."
            )

        # 10. Budget cap
        if day.estimated_total_inr > budget_cap:
            violations.append(
                f"Day {day.day_number}: estimated ₹{day.estimated_total_inr} exceeds budget cap ₹{budget_cap}."
            )

        for idx, stop in enumerate(day.stops):
            # Duplicate attractions check
            if stop.role == StopRole.ATTRACTION:
                if stop.place.place_id in seen_attractions:
                    violations.append(
                        f"Day {day.day_number}: duplicate attraction {stop.place.name!r}."
                    )
                seen_attractions.add(stop.place.place_id)

                # Mobility safety check
                if needs_easy and stop.place.mobility_access == MobilityAccess.STEEP_CLIMB:
                    violations.append(
                        f"Day {day.day_number}: {stop.place.name!r} has steep_climb access unsuitable for profile."
                    )

                closed_days = getattr(stop.place, "closed_weekdays", []) or []
                if day_weekday is not None and day_weekday in closed_days:
                    violations.append(
                        f"Day {day.day_number}: {stop.place.name!r} is closed on {day.weekday_label or day.date_iso}."
                    )

            # Diet safety check
            if stop.role in {StopRole.LUNCH, StopRole.DINNER} and prof.diet in {
                DietPreference.VEG,
                DietPreference.JAIN,
                DietPreference.VEGAN,
            }:
                if _has_non_veg_signal(stop.place):
                    violations.append(
                        f"Day {day.day_number}: {stop.place.name!r} conflicts with {prof.diet.value} diet."
                    )

            # 3. Opening hours check (for sightseeing/meals, skip stay start/end bounds)
            if stop.role in {StopRole.ATTRACTION, StopRole.LUNCH, StopRole.DINNER}:
                if stop.arrival_min < stop.open_min:
                    violations.append(
                        f"Day {day.day_number}: arrives at {stop.place.name!r} ({stop.arrival_time}) before open ({stop.open_min})."
                    )
                if stop.departure_min > stop.close_min:
                    violations.append(
                        f"Day {day.day_number}: departs {stop.place.name!r} ({stop.departure_time}) after close ({stop.close_min})."
                    )
                if stop.departure_min > max_day_end:
                    violations.append(
                        f"Day {day.day_number}: stop {stop.place.name!r} ends past day_end ({max_day_end})."
                    )

            # 4 & 5. Travel gap and leg consistency
            if idx < len(day.legs):
                leg = day.legs[idx]
                next_stop = day.stops[idx + 1]
                if leg.from_place_id != stop.place.place_id or leg.to_place_id != next_stop.place.place_id:
                    violations.append(
                        f"Day {day.day_number}: leg {idx} endpoints do not match consecutive stops."
                    )
                if leg.distance_km >= 0.05 and leg.travel_min < cfg.routing.min_leg_minutes:
                    violations.append(
                        f"Day {day.day_number}: leg {idx} travel_min={leg.travel_min} below minimum."
                    )
                if next_stop.arrival_min < stop.departure_min + leg.travel_min:
                    violations.append(
                        f"Day {day.day_number}: overlaps or violates travel gap between {stop.place.name!r} and {next_stop.place.name!r}."
                    )

        if day.attractions_count == 0:
            warnings.append(f"Day {day.day_number}: zero attractions fit under current constraints.")

    return PlanValidationResult(
        passed=len(violations) == 0,
        checks_run=checks_run,
        violations=violations,
        warnings=warnings,
    )
