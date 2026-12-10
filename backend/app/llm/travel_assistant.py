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
    history: list[Any] | None = None,
) -> tuple[str, bool]:
    """Optionally tighten tone with LLM using conversation history without fabricating facts."""
    if not settings.llm_configured:
        return grounded_answer, False
    system_prompt = (
        "You are Raahi's concise Rajasthan travel companion chatbot. Respond warmly and naturally "
        "in 2-4 crisp sentences. STRICT RULE: Use ONLY facts, prices, times, and place names in "
        "the Grounded Answer and Context below. Never repeat previous phrasing verbatim or invent hours/prices."
    )
    history_msgs = [
        {"role": t.role, "content": t.text}
        for t in (history or [])[-4:]
        if getattr(t, "text", "").strip()
    ]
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
                    "temperature": 0.35,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        *history_msgs,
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


def _collect_shown_ids(req: AssistantQueryRequest, all_places: list[Place]) -> set[str]:
    shown = set(req.excluded_place_ids or [])
    prior_assistant_text = " ".join(
        t.text.lower() for t in (req.history or []) if t.role == "assistant"
    )
    if prior_assistant_text:
        for p in all_places:
            if len(p.name) >= 4 and p.name.lower() in prior_assistant_text:
                shown.add(p.place_id)
    return shown


def _find_named_place(msg_l: str, all_places: list[Place]) -> Place | None:
    best: Place | None = None
    best_len = 0
    for p in all_places:
        nm = p.name.lower().strip()
        if len(nm) >= 5 and re.search(rf"\b{re.escape(nm)}\b", msg_l):
            if len(nm) > best_len:
                best = p
                best_len = len(nm)
    return best


def _previous_user_topic(history: list[Any]) -> str:
    user_msgs = [t.text.lower() for t in history if getattr(t, "role", "") == "user" and getattr(t, "text", "").strip()]
    if len(user_msgs) >= 2:
        return user_msgs[-2]
    return user_msgs[0] if user_msgs else ""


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

    shown_ids = _collect_shown_ids(req, all_places)
    asks_for_more = bool(
        re.search(
            r"\b(more|else|other|another|different|next|alternatives?|new options?)\b",
            msg_l,
        )
    )
    active_exclusions = (scheduled_ids | shown_ids) if (asks_for_more or shown_ids) else scheduled_ids

    # 0. Greetings, gratitude & assistant help
    is_short_greeting = bool(
        re.match(
            r"^(?:hi+|hello+|hey+|namaste|padharo|hii+|good\s+(?:morning|afternoon|evening))\b[!.,\s]*$",
            msg_l,
        )
    )
    if is_short_greeting or any(ph in msg_l for ph in ("what can you do", "how can you help", "who are you")):
        if plan and upcoming_stop:
            answer = (
                f"**Padharo! {city_cfg.display_name} Trip Helper**\n"
                f"• **Today:** Day {day_num} ({len(pending_stops)} pending stop(s))\n"
                f"• **Next up:** {upcoming_stop.place.name} at {upcoming_stop.arrival_time}\n"
                "• **Ask me:** Remaining budget, nearby veg food, weather swaps, safety tips, or monument details"
            )
        else:
            answer = (
                f"**Padharo! {city_cfg.display_name} Travel Helper**\n"
                "• **Ideas:** Forts, temples, bazaars, viewpoints & veg local food\n"
                "• **Live help:** Weather checks, emergency helplines & scam alerts\n"
                "• **Tip:** Save or load a trip plan anytime for stop-by-stop guidance"
            )
        return AssistantQueryResponse(
            answer=answer,
            intent="greeting",
            context_used=context_used,
            follow_up_prompts=[
                "What is on my schedule today?",
                "I have two hours free. What can I visit?",
                "How much of my budget is remaining?",
            ],
        )

    if re.search(r"^(?:thanks?|thank\s+you|great|awesome|ok+|cool|nice)\b[!.,\s]*$", msg_l):
        return AssistantQueryResponse(
            answer="You are welcome! Ping me anytime during your trip if plans shift or you want nearby spots.",
            intent="acknowledgement",
            context_used=context_used,
            follow_up_prompts=["What should I visit tomorrow?", "Safety tips for this area"],
        )

    # 1. Safety, scams & emergency helplines
    if any(w in msg_l for w in ("safety", "scam", "scams", "safe", "emergency", "police", "ambulance", "hospital", "helpline", "tout")):
        if safety:
            contacts_str = " · ".join(f"{c.label}: {c.number}" for c in safety.emergency_numbers[:3])
            bullets = [f"**{city_cfg.display_name} Safety Quick-Check**", f"• **Emergency:** {contacts_str}"]
            if safety.area_cautions:
                bullets.append(f"• **Area tip ({safety.area_cautions[0].area}):** {safety.area_cautions[0].advice}")
            if safety.scam_warnings:
                bullets.append(f"• **Scam watch ({safety.scam_warnings[0].title}):** {safety.scam_warnings[0].how_to_avoid}")
            answer = "\n".join(bullets)
        else:
            answer = (
                "**Safety Quick-Check**\n"
                "• **Emergency:** 112 (All-in-One) · 100 (Police) · 108 (Ambulance)\n"
                "• **Transit:** Use metered or app-booked rides and confirm attraction tickets at official counters."
            )
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
        return AssistantQueryResponse(
            answer=polished,
            intent="safety_info",
            used_llm=used_llm,
            context_used=context_used,
            follow_up_prompts=["How do I reach the next attraction?", "Find good vegetarian restaurants nearby"],
        )

    # 2. Schedule / Stay / Base Hotel overview
    if any(w in msg_l for w in ("hotel", "stay", "haveli", "staying", "where am i staying")):
        if plan:
            answer = (
                f"Your base stay is {plan.base_stay.name} in {plan.base_stay.area} "
                f"(estimated ₹{plan.stay_nightly_inr:,}/night). {plan.stay_why_this}"
            )
        else:
            stays = [p for p in all_places if p.category == PlaceCategory.STAY]
            picks = _rank_nearby_places(
                candidates=stays,
                anchor_lat=anchor_lat,
                anchor_lon=anchor_lon,
                excluded_ids=active_exclusions,
                free_min=None,
                diet_filter=None,
                affordable_only=False,
                cfg=cfg,
                limit=3,
            )
            names = ", ".join(sp.place.name for sp in picks)
            return AssistantQueryResponse(
                answer=f"No trip plan is active yet; popular {city_cfg.display_name} stay picks near center include {names or 'verified central havelis'}.",
                intent="stay_suggestions",
                context_used=context_used,
                suggested_places=picks,
            )
        return AssistantQueryResponse(
            answer=answer,
            intent="stay_info",
            context_used=context_used,
            follow_up_prompts=["What is on my schedule today?", "How much budget is remaining?"],
        )

    if any(ph in msg_l for ph in ("my schedule", "today's plan", "today plan", "my itinerary", "my plan", "what am i doing", "what is planned", "whats planned")):
        if not plan:
            return AssistantQueryResponse(
                answer=f"You haven't selected a saved {city_cfg.display_name} plan yet. Open /plan or generate your itinerary from Home to see today's schedule.",
                intent="schedule_overview",
                context_used=context_used,
                missing_context=["active_plan"],
            )
        d_obj = plan.days[day_num - 1]
        stops_lines = [
            f"• **{s.arrival_time}** — {s.place.name}" + (" (done)" if s.status == "arrived" else "")
            for s in d_obj.stops
            if s.role not in {StopRole.STAY_START, StopRole.STAY_END}
        ]
        answer = (
            f"**{d_obj.title}** ({d_obj.total_distance_km:.1f} km · ~{d_obj.total_travel_min} min travel)\n"
            + ("\n".join(stops_lines) if stops_lines else "• No stops scheduled yet.")
        )
        return AssistantQueryResponse(
            answer=answer,
            intent="schedule_overview",
            context_used=context_used,
            proposed_actions=[AssistantActionSuggestion(action_type="view_map", label="Open Route Map")],
            follow_up_prompts=["What should I visit tomorrow?", "I am running late"],
        )

    # 3. Budget questions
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
            polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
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
                f"**Day {day_num} & Trip Budget**\n"
                f"• **Day {day_num} spent:** ₹{day_row.actual_inr:,} of ₹{day_row.planned_inr:,} est.\n"
                f"• **Trip spent total:** ₹{budget.total_actual_inr:,}\n"
                f"• **Remaining budget:** ₹{budget.remaining_inr:,}"
            )
        else:
            answer = (
                "**Trip Budget Summary**\n"
                f"• **Planned total:** ₹{budget.total_planned_inr:,} (with buffer)\n"
                f"• **Spent so far:** ₹{budget.total_actual_inr:,}\n"
                f"• **Remaining:** ₹{budget.remaining_inr:,} ({budget.overall_status.value.replace('_', ' ')})"
            )
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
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
            weather_bullet = f"• **Live weather ({city_cfg.display_name}):** {weather_summary}"
        else:
            missing_context.append("live_weather_feed")
            weather_bullet = "• **Live weather:** Forecast feed unavailable offline"
        bullets = ["**Weather & Indoor Options**", weather_bullet]
        if outdoor_stops:
            bullets.append(f"• **Outdoor stops on Day {day_num}:** {', '.join(outdoor_stops)}")
        elif day_obj:
            bullets.append(f"• **Day {day_num} mix:** Already mostly indoor or sheltered stops")
        bullets.append(f"• **Backup:** Indoor picks are below — use the button to preview a Rain-Safe swap for Day {day_num} (keeps locked stops)")
        answer = "\n".join(bullets)
        actions = [
            AssistantActionSuggestion(
                action_type="replan",
                label=f"Preview Rain-Safe Switch (Day {day_num})",
                day_number=day_num,
                requires_confirmation=True,
                replan_payload=ReplanRequest(day_number=day_num, reason=ReplanReason.RAIN),
            )
        ] if plan else []
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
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

    # 3b. Specific Place lookup if traveler names a catalog spot directly
    named_place = _find_named_place(msg_l, all_places)
    if named_place is not None and not any(w in msg_l for w in ("skip", "remove", "replace", "late", "delay")):
        leg = estimate_travel_leg(anchor_lat, anchor_lon, named_place.lat, named_place.lon, cfg.routing)
        on_plan = named_place.place_id in scheduled_ids
        hours_str = (
            f"{named_place.typical_open_time}–{named_place.typical_close_time}"
            if named_place.typical_open_time and named_place.typical_close_time
            else "timings unconfirmed"
        )
        fee_parts: list[str] = []
        if named_place.entry_fee_indian_inr is not None:
            fee_parts.append(f"Indian ₹{named_place.entry_fee_indian_inr}")
        if named_place.entry_fee_student_inr is not None:
            fee_parts.append(f"Student ₹{named_place.entry_fee_student_inr}")
        if named_place.entry_fee_foreign_inr is not None:
            fee_parts.append(f"Foreign ₹{named_place.entry_fee_foreign_inr}")
        place_bullets = [
            f"**{named_place.name}** ({named_place.area} · {named_place.subcategory.replace('_', ' ')})",
            f"• **About:** {named_place.short_description}",
            f"• **Hours & transit:** {hours_str} ({'OSM' if named_place.opening_hours_osm and not named_place.hours_is_estimate else 'est.'}) · ~{leg.distance_km:.1f} km ({leg.travel_min} min) from {anchor_label}",
        ]
        if fee_parts:
            place_bullets.append(f"• **Tickets ({'est.' if named_place.price_is_estimate else 'guide'}):** {', '.join(fee_parts)}")
        if named_place.safety_note:
            place_bullets.append(f"• **Tip:** {named_place.safety_note}")
        place_bullets.append("• **Trip status:** Already in your itinerary" if on_plan else f"• **Trip status:** Not yet in Day {day_num} — use below to add it")
        answer = "\n".join(place_bullets)
        actions = (
            [
                AssistantActionSuggestion(
                    action_type="add_stop",
                    label=f"Add {named_place.name} to Day {day_num}",
                    day_number=day_num,
                    place_id=named_place.place_id,
                    requires_confirmation=True,
                    edit_payload=PlanEditRequest(
                        action=PlanEditAction.ADD_STOP,
                        day_number=day_num,
                        place_id=named_place.place_id,
                    ),
                )
            ]
            if (plan and not on_plan and named_place.category == PlaceCategory.ATTRACTION)
            else []
        )
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
        return AssistantQueryResponse(
            answer=polished,
            intent="place_lookup",
            used_llm=used_llm,
            context_used=context_used,
            suggested_places=[
                AssistantSuggestedPlace(
                    place=named_place,
                    distance_km=round(leg.distance_km, 2),
                    travel_min=leg.travel_min,
                    reason=f"{leg.distance_km:.1f} km (~{leg.travel_min} min) from {anchor_label} · {named_place.area}",
                    already_in_itinerary=on_plan,
                )
            ],
            proposed_actions=actions,
            follow_up_prompts=["Suggest something else nearby", "How much budget is remaining?"],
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
            fee_bits.append(f"Indian ₹{p.entry_fee_indian_inr}")
        if p.entry_fee_student_inr is not None:
            fee_bits.append(f"Student ₹{p.entry_fee_student_inr}")
        brief_lines = [
            f"**Before Visiting {p.name}** ({p.area})",
            f"• **Plan:** ~{upcoming_stop.duration_min or p.estimated_duration_min or 60} min · Hours {p.typical_open_time or 'N/A'}–{p.typical_close_time or 'N/A'} ({'OSM hours' if p.opening_hours_osm and not p.hours_is_estimate else 'estimate'})",
        ]
        if fee_bits:
            brief_lines.append(f"• **Entry guide:** {', '.join(fee_bits)}")
        if p.safety_note or upcoming_stop.safety_alert:
            brief_lines.append(f"• **Tip:** {p.safety_note or upcoming_stop.safety_alert}")
        elif safety and safety.scam_warnings:
            brief_lines.append(f"• **Caution:** Watch out for '{safety.scam_warnings[0].title}' near popular gates.")
        answer = "\n".join(brief_lines)
        polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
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

    # 5. Vibe-aware / Food / Free-time / Conversational "More" handler
    effective_query = f"{_previous_user_topic(req.history)} {msg_l}" if (asks_for_more and req.history) else msg_l
    want_food = any(w in effective_query for w in ("restaurant", "food", "eat", "cafe", "lunch", "dinner", "chai", "breakfast", "street food", "sweets", "veg", "vegetarian"))
    want_veg = "veg" in effective_query or "vegetarian" in effective_query or (plan is not None and plan.profile_used.diet == DietPreference.VEG)

    vibe_filters: list[tuple[tuple[str, ...], str, set[str]]] = [
        (("market", "bazaar", "shop", "shopping", "souvenir", "textile", "handicraft"), "markets & local bazaars", {"shopping", "bazaar_shopping"}),
        (("fort", "palace", "heritage", "history", "monument", "stepwell"), "heritage monuments & forts", {"heritage", "fort_palace", "monument", "heritage_site"}),
        (("temple", "mandir", "spiritual", "calm", "darshan", "ghat"), "temples & calm spaces", {"spiritual", "temple_spiritual"}),
        (("museum", "art", "gallery", "culture"), "museums & art spaces", {"art_culture", "museum", "art_gallery"}),
        (("nature", "park", "garden", "lake", "hill", "view", "viewpoint", "walk", "outdoor"), "lakes, gardens & scenic viewpoints", {"nature", "park_garden", "viewpoint"}),
    ]
    matched_topic = ""
    matched_tags: set[str] = set()
    for words, topic_name, tags in vibe_filters:
        if any(w in effective_query for w in words):
            matched_topic = topic_name
            matched_tags = tags
            break

    if want_food:
        pool = [p for p in all_places if p.category == PlaceCategory.FOOD]
    elif matched_tags:
        pool = [
            p
            for p in all_places
            if p.category == PlaceCategory.ATTRACTION
            and (p.subcategory in matched_tags or any(v in matched_tags for v in p.vibes))
        ] or [p for p in all_places if p.category == PlaceCategory.ATTRACTION]
    else:
        pool = [p for p in all_places if p.category == PlaceCategory.ATTRACTION]

    # Relaxed / less tiring intent inside Assistant offers confirmable pace action
    if any(ph in msg_l for ph in ("less tiring", "relaxed", "too packed", "lighter")) and plan:
        return AssistantQueryResponse(
            answer=(
                f"Day {day_num} currently has {len([s for s in plan.days[day_num - 1].stops if s.role == StopRole.ATTRACTION])} stops "
                f"({plan.days[day_num - 1].total_distance_km:.1f} km). Confirm below to ease Day {day_num} to a relaxed pace while keeping locked spots intact."
            ),
            intent="edit_pace_suggest",
            context_used=context_used,
            proposed_actions=[
                AssistantActionSuggestion(
                    action_type="edit_pace",
                    label=f"Make Day {day_num} Relaxed",
                    day_number=day_num,
                    requires_confirmation=True,
                    edit_payload=PlanEditRequest(
                        action=PlanEditAction.UPDATE_PREFERENCES,
                        day_number=day_num,
                        pace="relaxed",
                    ),
                )
            ],
            follow_up_prompts=["What is on my schedule today?", "How much budget is remaining?"],
        )

    picks = _rank_nearby_places(
        candidates=pool,
        anchor_lat=anchor_lat,
        anchor_lon=anchor_lon,
        excluded_ids=active_exclusions,
        free_min=free_min,
        diet_filter="veg" if want_veg else None,
        affordable_only=False,
        cfg=cfg,
        limit=4,
    )
    if not picks and active_exclusions != scheduled_ids:
        # Reset shown_ids only if user exhausted every unique unscheduled pick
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

    label_kind = (
        "vegetarian dining"
        if (want_veg and want_food)
        else ("local dining" if want_food else (matched_topic or "unvisited sights"))
    )
    window_note = f" fitting ~{free_min} min" if free_min else ""
    fresh_prefix = "Here are more fresh " if asks_for_more else "Top "
    names_preview = ", ".join(sp.place.name for sp in picks[:3])
    answer = (
        f"{fresh_prefix}{label_kind} in {city_cfg.display_name} near {anchor_label}{window_note}: {names_preview}."
        if picks
        else f"No nearby {label_kind} fit within {free_min or 90} min from {anchor_label} excluding planned stops."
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
    polished, used_llm = _polish_with_llm(msg, answer, context_used, cfg_settings, req.history)
    return AssistantQueryResponse(
        answer=polished,
        intent="nearby_free_time",
        used_llm=used_llm,
        context_used=context_used,
        suggested_places=picks,
        proposed_actions=actions,
        follow_up_prompts=[
            "Suggest something else",
            "How much budget is remaining?",
            "Safety & scam tips for this area",
        ],
    )
