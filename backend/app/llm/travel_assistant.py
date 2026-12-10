"""Context-aware In-Trip AI Travel Assistant grounded in saved trip, budget, and city catalog.

Retrieves only relevant context for the user's question (active day, upcoming stop,
budget ledger, safety tips, and nearby unvisited places), never inventing live
weather, hours, or prices, and always marking itinerary edits as confirmable actions.
"""

from __future__ import annotations

from collections.abc import Callable
import os
import re
import time
from typing import Any

import httpx

from app.config.city_loader import CityConfig
from app.config.planner_config import PlannerConfig, load_planner_config
from app.config.settings import Settings, get_settings
from app.core.logging import get_logger
from app.models.assistant import (
    AssistantActionSuggestion,
    AssistantQueryRequest,
    AssistantQueryResponse,
    AssistantSuggestedPlace,
)
from app.models.budget import BudgetSummaryResponse
from app.models.place import BudgetTier, IndoorOutdoor, Place, PlaceCategory
from app.models.plan import (
    PlanEditAction,
    PlanEditRequest,
    ReplanReason,
    ReplanRequest,
    ScheduledStop,
    StopRole,
    TripPlan,
)
from app.models.profile import DietPreference
from app.models.safety import CitySafetyResponse
from app.services.geo import haversine_km
from app.services.routing import estimate_travel_leg

logger = get_logger("llm.travel_assistant")

_FREE_HOUR_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)\b", re.IGNORECASE)
_FREE_MIN_RE = re.compile(r"\b(\d{2,3})\s*(?:min|mins|minute|minutes)\b", re.IGNORECASE)
_WEATHER_CACHE: dict[tuple[float, float], tuple[float, str]] = {}
_WMO_LABELS = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog / haze",
    48: "Fog / haze",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Steady drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Rain showers",
    81: "Showers",
    82: "Heavy showers",
    95: "Thunderstorm risk",
}


def _fetch_open_meteo_summary(lat: float, lon: float) -> str | None:
    """Fetch current weather from Open-Meteo (free, no key) with 15m cache & offline fallback."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return None
    key = (round(lat, 2), round(lon, 2))
    now = time.monotonic()
    cached = _WEATHER_CACHE.get(key)
    if cached and now - cached[0] < 900:
        return cached[1]
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,precipitation,weather_code",
                    "daily": "temperature_2m_max,precipitation_probability_max",
                    "timezone": "Asia/Kolkata",
                    "forecast_days": 1,
                },
            )
            resp.raise_for_status()
            data = resp.json()
        cur = data.get("current") or {}
        daily = data.get("daily") or {}
        temp = cur.get("temperature_2m")
        code = int(cur.get("weather_code", -1)) if cur.get("weather_code") is not None else -1
        cond = _WMO_LABELS.get(code, "Mixed conditions")
        rain_probs = daily.get("precipitation_probability_max") or []
        max_temps = daily.get("temperature_2m_max") or []
        rain_note = f", max rain chance {int(rain_probs[0])}%" if rain_probs else ""
        peak_note = f", day high {round(float(max_temps[0]))}°C" if max_temps else ""
        if temp is None:
            return None
        summary = f"{round(float(temp))}°C, {cond}{peak_note}{rain_note} (Open-Meteo live check)"
        _WEATHER_CACHE[key] = (now, summary)
        return summary
    except Exception:
        return None


def _extract_free_minutes(msg: str, explicit_free_min: int | None) -> int | None:
    if explicit_free_min is not None:
        return explicit_free_min
    if m_hr := _FREE_HOUR_RE.search(msg):
        return max(30, min(600, int(float(m_hr.group(1)) * 60)))
    if m_min := _FREE_MIN_RE.search(msg):
        return max(15, min(600, int(m_min.group(1))))
    if any(w in msg.lower() for w in ("two hours", "2 hours", "couple of hours")):
        return 120
    if "one hour" in msg.lower():
        return 60
    return None


def _polish_with_llm(
    message: str,
    grounded_answer: str,
    context_lines: list[str],
    settings: Settings,
) -> tuple[str, bool]:
    """Optionally tighten tone with LLM without adding external unverified claims."""
    if not settings.llm_configured:
        return grounded_answer, False
    system_prompt = (
        "You are Raahi's concise Rajasthan trip helper. Rewrite the grounded response naturally "
        "in 2-4 crisp sentences. STRICT RULE: Use ONLY facts, prices, times, and place names in "
        "the Grounded Answer and Context below. Do NOT invent any prices, hours, or weather."
    )
    user_prompt = (
        f"User question: {message}\n"
        f"Context:\n" + "\n".join(context_lines[:6]) + "\n"
        f"Grounded Answer:\n{grounded_answer}"
    )
    try:
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        with httpx.Client(timeout=7.0) as client:
            resp = client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
            return (text or grounded_answer), True
    except Exception as exc:
        logger.warning("Assistant LLM fallback (%s)", type(exc).__name__)
        return grounded_answer, False


def _find_pending_and_active_stops(plan: TripPlan | None, day_number: int) -> tuple[list[ScheduledStop], ScheduledStop | None]:
    if plan is None or not plan.days:
        return [], None
    idx = max(0, min(len(plan.days) - 1, day_number - 1))
    day = plan.days[idx]
    pending = [
        s
        for s in day.stops
        if s.role not in {StopRole.STAY_START, StopRole.STAY_END}
        and (s.status or "pending") == "pending"
    ]
    return pending, (pending[0] if pending else (day.stops[1] if len(day.stops) > 1 else None))


def _rank_nearby_places(
    *,
    candidates: list[Place],
    anchor_lat: float,
    anchor_lon: float,
    excluded_ids: set[str],
    free_min: int | None,
    diet_filter: str | None,
    affordable_only: bool,
    cfg: PlannerConfig,
    limit: int = 4,
) -> list[AssistantSuggestedPlace]:
    results: list[tuple[float, AssistantSuggestedPlace]] = []
    for p in candidates:
        if p.place_id in excluded_ids:
            continue
        if diet_filter == "veg" and p.category == PlaceCategory.FOOD:
            has_veg = any(t in p.diet_tags for t in ("veg", "vegan", "jain_friendly")) or (
                "non_veg" not in p.diet_tags and not p.is_chain
            )
            if not has_veg:
                continue
        if affordable_only and p.budget_tier not in {BudgetTier.FREE, BudgetTier.BUDGET}:
            continue
        leg = estimate_travel_leg(anchor_lat, anchor_lon, p.lat, p.lon, cfg.routing)
        dist = leg.distance_km
        visit_min = p.estimated_duration_min or (45 if p.category == PlaceCategory.FOOD else 60)
        if free_min is not None:
            # Round-trip buffer check so suggestion realistically fits available free window
            if leg.travel_min * 2 + min(visit_min, 45) > free_min:
                continue
        if dist > 8.5 and free_min is not None and free_min <= 150:
            continue

        rank_val = (p.popularity_rank_score * 0.7) - (dist * 8.0) + (8.0 if p.is_must_see else 0.0)
        hours_hint = (
            f"{p.typical_open_time}–{p.typical_close_time}"
            if p.typical_open_time and p.typical_close_time
            else "timings unconfirmed"
        )
        reason = (
            f"{dist:.1f} km (~{leg.travel_min} min) away · {p.area} · {hours_hint}"
            + (" · Must-See" if p.is_must_see else "")
        )
        results.append(
            (
                rank_val,
                AssistantSuggestedPlace(
                    place=p,
                    distance_km=round(dist, 2),
                    travel_min=leg.travel_min,
                    reason=reason,
                    already_in_itinerary=False,
                ),
            )
        )
    results.sort(key=lambda item: -item[0])
    return [item[1] for item in results[:limit]]


def answer_travel_query(
    *,
    req: AssistantQueryRequest,
    plan: TripPlan | None,
    budget: BudgetSummaryResponse | None,
    safety: CitySafetyResponse | None,
    all_places: list[Place],
    city_cfg: CityConfig,
    planner_cfg: PlannerConfig | None = None,
    settings: Settings | None = None,
    weather_fetcher: Callable[[float, float], str | None] | None = None,
) -> AssistantQueryResponse:
    """Resolve an in-trip traveler question using scoped trip, budget, and city context."""
    cfg = planner_cfg or load_planner_config()
    cfg_settings = settings or get_settings()
    msg = req.message.strip()
    msg_l = msg.lower()
    free_min = _extract_free_minutes(msg, req.free_minutes)

    day_num = max(1, req.day_number)
    if plan and plan.days:
        day_num = min(len(plan.days), day_num)
    pending_stops, upcoming_stop = _find_pending_and_active_stops(plan, day_num)

    scheduled_ids: set[str] = set()
    if plan:
        scheduled_ids = {
            s.place.place_id
            for d in plan.days
            for s in d.stops
            if s.role not in {StopRole.STAY_START, StopRole.STAY_END}
        }

    # Anchor location priority: explicit permitted GPS -> upcoming stop -> base stay -> city center
    context_used: list[str] = [f"city:{city_cfg.display_name}"]
    missing_context: list[str] = []
    if req.user_lat is not None and req.user_lon is not None:
        anchor_lat, anchor_lon = req.user_lat, req.user_lon
        anchor_label = "your current location"
        context_used.append("location:user_gps")
    elif upcoming_stop is not None:
        anchor_lat, anchor_lon = upcoming_stop.place.lat, upcoming_stop.place.lon
        anchor_label = upcoming_stop.place.name
        context_used.append(f"stop:{upcoming_stop.place.name}")
    elif plan is not None:
        anchor_lat, anchor_lon = plan.base_stay.lat, plan.base_stay.lon
        anchor_label = plan.base_stay.name
        context_used.append(f"stay:{plan.base_stay.name}")
    else:
        anchor_lat, anchor_lon = city_cfg.center.lat, city_cfg.center.lon
        anchor_label = f"{city_cfg.display_name} center"

    if plan:
        context_used.append(f"plan:Day {day_num}/{len(plan.days)}")
    if budget:
        context_used.append("budget:live_ledger")

    # 1. Budget questions
    if any(w in msg_l for w in ("budget", "spent", "remaining", "money", "cost", "affordable", "cheap")):
        want_cheap_food = any(w in msg_l for w in ("eat", "food", "restaurant", "lunch", "dinner", "cafe"))
        if want_cheap_food:
            food_cands = [p for p in all_places if p.category == PlaceCategory.FOOD]
            picks = _rank_nearby_places(
                candidates=food_cands,
                anchor_lat=anchor_lat,
                anchor_lon=anchor_lon,
                excluded_ids=scheduled_ids,
                free_min=None,
                diet_filter="veg" if (plan and plan.profile_used.diet == DietPreference.VEG) else None,
                affordable_only=True,
                cfg=cfg,
            )
            budget_note = (
                f" You have ₹{budget.remaining_inr:,} remaining in your planned budget."
                if budget
                else ""
            )
            answer = (
                f"Here are affordable local spots near {anchor_label} not already on your itinerary.{budget_note}"
                if picks
                else f"No extra budget spots found close to {anchor_label}; check /explore under Food for wider city options."
            )
            polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings)
            return AssistantQueryResponse(
                answer=polished,
                intent="budget_food",
                used_llm=used_llm,
                context_used=context_used,
                suggested_places=picks,
                proposed_actions=[
                    AssistantActionSuggestion(action_type="open_budget", label="Open Budget Ledger"),
                ],
                follow_up_prompts=["How much have I spent today?", "Find vegetarian cafes nearby"],
            )

        if budget is None:
            missing_context.append("saved_plan_budget")
            return AssistantQueryResponse(
                answer="Generate or select a saved trip plan first so I can calculate your exact planned budget and live expenses.",
                intent="budget_status",
                context_used=context_used,
                missing_context=missing_context,
                follow_up_prompts=["Suggest affordable places to eat"],
            )

        day_row = next((d for d in budget.days if d.day_number == day_num), None)
        if "today" in msg_l and day_row:
            answer = (
                f"On Day {day_num}, you have logged ₹{day_row.actual_inr:,} against a planned estimate of ₹{day_row.planned_inr:,}. "
                f"Across your whole trip, ₹{budget.total_actual_inr:,} spent leaves ₹{budget.remaining_inr:,} remaining."
            )
        else:
            answer = (
                f"Your planned total budget is ₹{budget.total_planned_inr:,} (including buffer). "
                f"You have spent ₹{budget.total_actual_inr:,} so far, leaving ₹{budget.remaining_inr:,} remaining ({budget.overall_status.value.replace('_', ' ')})."
            )
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings)
        return AssistantQueryResponse(
            answer=polished,
            intent="budget_status",
            used_llm=used_llm,
            context_used=context_used,
            proposed_actions=[AssistantActionSuggestion(action_type="open_budget", label="Log or View Expenses")],
            follow_up_prompts=["Suggest affordable places to eat", "How much have I spent today?"],
        )

    # 2. Weather & indoor guidance
    if any(w in msg_l for w in ("rain", "raining", "weather", "indoor", "hot", "heat", "storm")):
        day_obj = plan.days[day_num - 1] if (plan and plan.days) else None
        outdoor_stops = (
            [
                s.place.name
                for s in day_obj.stops
                if s.role == StopRole.ATTRACTION and s.place.indoor_outdoor == IndoorOutdoor.OUTDOOR
            ]
            if day_obj
            else []
        )
        indoor_picks = _rank_nearby_places(
            candidates=[
                p
                for p in all_places
                if p.category == PlaceCategory.ATTRACTION
                and p.indoor_outdoor in {IndoorOutdoor.INDOOR, IndoorOutdoor.MIXED}
            ],
            anchor_lat=anchor_lat,
            anchor_lon=anchor_lon,
            excluded_ids=scheduled_ids,
            free_min=None,
            diet_filter=None,
            affordable_only=False,
            cfg=cfg,
        )
        weather_summary = (
            weather_fetcher(anchor_lat, anchor_lon)
            if weather_fetcher is not None
            else _fetch_open_meteo_summary(anchor_lat, anchor_lon)
        )
        outdoor_note = (
            f" Day {day_num} currently has outdoor stops ({', '.join(outdoor_stops)})."
            if outdoor_stops
            else (f" Day {day_num} already relies mostly on indoor or sheltered sights." if day_obj else "")
        )
        if weather_summary:
            context_used.append("weather:open-meteo")
            weather_lead = f"Live weather near {city_cfg.display_name}: {weather_summary}.{outdoor_note}"
        else:
            missing_context.append("live_weather_feed")
            weather_lead = f"Note: Live weather forecast feed is offline/unavailable.{outdoor_note}"
        answer = (
            f"{weather_lead} "
            "If rain or heat picks up, switch to indoor palaces, museums, or bazaars — I can run a Rain-Safe swap on Day "
            f"{day_num} while keeping your locked stops intact."
        )
        actions = [
            AssistantActionSuggestion(
                action_type="replan",
                label=f"Preview Rain-Safe Switch (Day {day_num})",
                day_number=day_num,
                requires_confirmation=True,
                replan_payload=ReplanRequest(day_number=day_num, reason=ReplanReason.RAIN),
            )
        ] if plan else []
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings)
        return AssistantQueryResponse(
            answer=polished,
            intent="weather_indoor",
            used_llm=used_llm,
            context_used=context_used,
            missing_context=missing_context,
            suggested_places=indoor_picks,
            proposed_actions=actions,
            follow_up_prompts=["What should I visit tomorrow?", "Find indoor coffee stops nearby"],
        )

    # 3. Travel info, pending stops & pre-visit briefing
    if any(w in msg_l for w in ("reach", "get to", "directions", "know before", "before visiting", "pending", "left today")):
        if "pending" in msg_l or "left" in msg_l:
            if not plan:
                return AssistantQueryResponse(
                    answer="No active trip plan is selected yet. Open or generate a trip to see pending stops.",
                    intent="pending_stops",
                    context_used=context_used,
                    missing_context=["active_plan"],
                )
            names = [s.place.name for s in pending_stops]
            answer = (
                f"On Day {day_num}, you still have {len(names)} pending stop(s): {', '.join(names)}."
                if names
                else f"All planned stops for Day {day_num} are marked arrived or skipped!"
            )
            return AssistantQueryResponse(
                answer=answer,
                intent="pending_stops",
                context_used=context_used,
                proposed_actions=[AssistantActionSuggestion(action_type="view_map", label="Open Route Map")],
                follow_up_prompts=["How do I reach the next attraction?", "Suggest something for the evening"],
            )

        if upcoming_stop is None:
            missing_context.append("upcoming_stop")
            return AssistantQueryResponse(
                answer=f"No upcoming stop found on Day {day_num}. Open your itinerary or switch days to inspect stop guidance.",
                intent="stop_guidance",
                context_used=context_used,
                missing_context=missing_context,
            )

        p = upcoming_stop.place
        day_obj = plan.days[day_num - 1] if plan else None
        leg = next((l for l in day_obj.legs if l.to_place_id == p.place_id), None) if day_obj else None
        if "reach" in msg_l or "get to" in msg_l or "directions" in msg_l:
            leg_text = (
                f"{p.name} is {leg.distance_km:.1f} km from {leg.from_name} (~{leg.travel_min} min via auto/cab; {leg.travel_source.replace('_', ' ')})."
                if leg
                else f"{p.name} sits in {p.area} ({city_cfg.display_name})."
            )
            answer = f"{leg_text} Scheduled window: {upcoming_stop.arrival_time}–{upcoming_stop.departure_time}."
            return AssistantQueryResponse(
                answer=answer,
                intent="directions",
                context_used=context_used,
                proposed_actions=[AssistantActionSuggestion(action_type="view_map", label="Show Route on Map", day_number=day_num, place_id=p.place_id)],
                follow_up_prompts=[f"What should I know before visiting {p.name}?", "I am running late"],
            )

        # Pre-visit briefing
        fee_bits = []
        if p.entry_fee_indian_inr is not None:
            fee_bits.append(f"Indian est. ₹{p.entry_fee_indian_inr}")
        if p.entry_fee_student_inr is not None:
            fee_bits.append(f"Student est. ₹{p.entry_fee_student_inr}")
        fee_text = f" Entry guide: {', '.join(fee_bits)}." if fee_bits else ""
        safety_text = f" Tip: {p.safety_note or upcoming_stop.safety_alert}" if (p.safety_note or upcoming_stop.safety_alert) else ""
        if not safety_text and safety and safety.scams:
            safety_text = f" Caution: watch out for '{safety.scams[0].title}' near popular gates."
        answer = (
            f"Before visiting {p.name} ({p.area}): plan ~{upcoming_stop.duration_min or p.estimated_duration_min or 60} min, "
            f"timings {p.typical_open_time or 'N/A'}–{p.typical_close_time or 'N/A'} "
            f"({'OSM hours' if p.opening_hours_osm and not p.hours_is_estimate else 'estimate'})."
            f"{fee_text}{safety_text}"
        )
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings)
        return AssistantQueryResponse(
            answer=polished,
            intent="pre_visit_brief",
            used_llm=used_llm,
            context_used=context_used,
            follow_up_prompts=["How do I reach the next attraction?", "How much budget is remaining?"],
        )

    # 4. Running late / skip stop / tomorrow / evening
    if any(w in msg_l for w in ("late", "delay", "skip", "tomorrow", "evening")):
        if "tomorrow" in msg_l and plan and day_num < len(plan.days):
            tmrw = plan.days[day_num]
            stops_list = [s.place.name for s in tmrw.stops if s.role == StopRole.ATTRACTION]
            answer = (
                f"Tomorrow (Day {tmrw.day_number}: {tmrw.title}) covers {', '.join(stops_list) or tmrw.zone_focus} "
                f"around {tmrw.zone_focus} ({tmrw.total_distance_km:.1f} km transit, est. ₹{tmrw.estimated_total_inr:,})."
            )
            return AssistantQueryResponse(
                answer=answer,
                intent="tomorrow_preview",
                context_used=context_used,
                proposed_actions=[
                    AssistantActionSuggestion(
                        action_type="edit_pace",
                        label=f"Make Day {tmrw.day_number} Relaxed",
                        day_number=tmrw.day_number,
                        requires_confirmation=True,
                        edit_payload=PlanEditRequest(action=PlanEditAction.UPDATE_PREFERENCES, day_number=tmrw.day_number, pace="relaxed"),
                    )
                ],
                follow_up_prompts=["Make tomorrow less tiring", "How much budget is remaining?"],
            )

        if "late" in msg_l or "delay" in msg_l:
            actions = (
                [
                    AssistantActionSuggestion(
                        action_type="replan",
                        label=f"Shift Day {day_num} Schedule (+90 min)",
                        day_number=day_num,
                        requires_confirmation=True,
                        replan_payload=ReplanRequest(day_number=day_num, reason=ReplanReason.LATE, delay_minutes=90),
                    )
                ]
                if plan
                else []
            )
            return AssistantQueryResponse(
                answer=(
                    f"If you are running late on Day {day_num}, confirm below to push remaining stops forward, "
                    "keep meal windows safe, and preserve any locked must-sees."
                ),
                intent="running_late",
                context_used=context_used,
                proposed_actions=actions,
                follow_up_prompts=["Which attractions are still pending?"],
            )

        if "skip" in msg_l and plan:
            day_attrs = [s for s in plan.days[day_num - 1].stops if s.role == StopRole.ATTRACTION]
            target = next((s for s in day_attrs if s.place.subcategory == "museum"), None) or (day_attrs[-1] if day_attrs else None)
            picks = _rank_nearby_places(
                candidates=[p for p in all_places if p.category == PlaceCategory.ATTRACTION],
                anchor_lat=anchor_lat,
                anchor_lon=anchor_lon,
                excluded_ids=scheduled_ids,
                free_min=free_min,
                diet_filter=None,
                affordable_only=False,
                cfg=cfg,
                limit=3,
            )
            actions: list[AssistantActionSuggestion] = []
            if target and picks:
                actions.append(
                    AssistantActionSuggestion(
                        action_type="replace_stop",
                        label=f"Replace {target.place.name} with {picks[0].place.name}",
                        day_number=day_num,
                        place_id=picks[0].place.place_id,
                        requires_confirmation=True,
                        edit_payload=PlanEditRequest(
                            action=PlanEditAction.REPLACE_STOP,
                            day_number=day_num,
                            place_id=target.place.place_id,
                            replacement_place_id=picks[0].place.place_id,
                        ),
                    )
                )
            return AssistantQueryResponse(
                answer=f"Here are unvisited alternatives near {anchor_label} if you skip {target.place.name if target else 'your next stop'}:",
                intent="skip_alternative",
                context_used=context_used,
                suggested_places=picks,
                proposed_actions=actions,
            )

        if "evening" in msg_l or "sunset" in msg_l:
            eve_cands = [
                p
                for p in all_places
                if p.category in {PlaceCategory.ATTRACTION, PlaceCategory.FOOD}
                and (p.is_evening_experience or p.best_time_of_day.value in {"evening", "night"} or "view" in p.subcategory)
            ]
            picks = _rank_nearby_places(
                candidates=eve_cands or [p for p in all_places if p.category == PlaceCategory.ATTRACTION],
                anchor_lat=anchor_lat,
                anchor_lon=anchor_lon,
                excluded_ids=scheduled_ids,
                free_min=None,
                diet_filter="veg" if (plan and plan.profile_used.diet == DietPreference.VEG) else None,
                affordable_only=False,
                cfg=cfg,
                limit=4,
            )
            actions = [
                AssistantActionSuggestion(
                    action_type="add_stop",
                    label=f"Add {picks[0].place.name} to Day {day_num}",
                    day_number=day_num,
                    place_id=picks[0].place.place_id,
                    requires_confirmation=True,
                    edit_payload=PlanEditRequest(action=PlanEditAction.ADD_STOP, day_number=day_num, place_id=picks[0].place.place_id),
                )
            ] if (plan and picks and picks[0].place.category == PlaceCategory.ATTRACTION) else []
            answer = (
                f"Top evening & sunset experiences near {anchor_label} not yet in your trip:"
                if picks
                else f"No separate evening highlights found near {anchor_label}."
            )
            return AssistantQueryResponse(
                answer=answer,
                intent="evening_suggestions",
                context_used=context_used,
                suggested_places=picks,
                proposed_actions=actions,
            )

    # 5. Nearby / free time / vegetarian restaurants default recommendation handler
    want_food = any(w in msg_l for w in ("restaurant", "food", "eat", "cafe", "lunch", "dinner", "veg", "vegetarian"))
    want_veg = "veg" in msg_l or "vegetarian" in msg_l or (plan is not None and plan.profile_used.diet == DietPreference.VEG)
    pool = [
        p
        for p in all_places
        if (p.category == PlaceCategory.FOOD if want_food else p.category == PlaceCategory.ATTRACTION)
    ]
    picks = _rank_nearby_places(
        candidates=pool,
        anchor_lat=anchor_lat,
        anchor_lon=anchor_lon,
        excluded_ids=scheduled_ids,
        free_min=free_min,
        diet_filter="veg" if want_veg else None,
        affordable_only=False,
        cfg=cfg,
        limit=4,
    )
    window_note = f" that fit within ~{free_min} min" if free_min else ""
    loc_note = (
        ""
        if req.user_lat is not None
        else " (using your planned stop as anchor — enable optional GPS if you want live proximity)"
    )
    answer = (
        f"Based on your {city_cfg.display_name} trip near {anchor_label}, here are top unvisited "
        f"{'vegetarian food' if want_veg and want_food else ('food' if want_food else 'places')}{window_note}{loc_note}:"
        if picks
        else f"No nearby places fit within {free_min or 90} min from {anchor_label} while excluding scheduled stops."
    )
    actions = [
        AssistantActionSuggestion(
            action_type="add_stop",
            label=f"Add {picks[0].place.name} to Day {day_num}",
            day_number=day_num,
            place_id=picks[0].place.place_id,
            requires_confirmation=True,
            edit_payload=PlanEditRequest(action=PlanEditAction.ADD_STOP, day_number=day_num, place_id=picks[0].place.place_id),
        )
    ] if (plan and picks and picks[0].place.category == PlaceCategory.ATTRACTION) else []
    polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings)
    return AssistantQueryResponse(
        answer=polished,
        intent="nearby_free_time",
        used_llm=used_llm,
        context_used=context_used,
        suggested_places=picks,
        proposed_actions=actions,
        follow_up_prompts=[
            "How much budget is remaining?",
            "It is raining — suggest indoor activities",
            "What should I visit tomorrow?",
        ],
    )
