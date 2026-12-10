"""Validated conversational itinerary editor calling existing deterministic planner operations.

AI/NL extracts only structured operation intents; all mutations pass through
apply_plan_edit / replan_day_in_plan / swap_attraction_in_plan and re-validate.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config.city_loader import CityConfig
from app.config.settings import Settings, get_settings
from app.core.logging import get_logger
from app.models.place import IndoorOutdoor, Place, PlaceCategory
from app.models.plan import (
    ChatEditResponse,
    PlanEditAction,
    PlanEditRequest,
    ReplanReason,
    ReplanRequest,
    StopRole,
    TripPlan,
)
from app.models.profile import TripPace
from app.planner.editor import apply_plan_edit
from app.planner.engine import swap_attraction_in_plan
from app.planner.replanner import replan_day_in_plan

logger = get_logger("llm.chat_editor")

_DAY_RE = re.compile(r"\bday\s*(\d{1,2})\b|\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\s+day\b", re.IGNORECASE)
_ORDINAL_DAY = {
    "first": 1, "1st": 1,
    "second": 2, "2nd": 2,
    "third": 3, "3rd": 3,
    "fourth": 4, "4th": 4,
    "fifth": 5, "5th": 5,
}
_BUDGET_RE = re.compile(r"(?:₹|rs\.?|inr|budget(?:\s+to)?)\s*(\d{3,6})\b", re.IGNORECASE)


def _extract_day_number(msg: str, total_days: int) -> int:
    m = _DAY_RE.search(msg)
    if not m:
        return 1
    if m.group(1):
        d = int(m.group(1))
    else:
        d = _ORDINAL_DAY.get(m.group(2).lower(), 1)
    return max(1, min(total_days, d))


def _find_place_in_text(msg: str, candidates: list[Place]) -> Place | None:
    msg_l = msg.lower()
    # Longest name match wins so 'Albert Hall Museum' matches cleanly over shorter partials
    sorted_cands = sorted(candidates, key=lambda p: -len(p.name))
    for p in sorted_cands:
        if p.name.lower() in msg_l:
            return p
    return None


def _llm_extract_edit_intent(
    message: str, plan: TripPlan, settings: Settings
) -> dict[str, Any] | None:
    if not settings.llm_configured:
        return None
    stops_summary = [
        f"Day {d.day_number}: " + ", ".join(s.place.name for s in d.stops if s.role == StopRole.ATTRACTION)
        for d in plan.days
    ]
    prompt = (
        "Convert this user itinerary edit message into a single strict JSON object.\n"
        "Allowed operations:\n"
        '{"op":"pace","pace":"relaxed|moderate|packed","day_number":int}\n'
        '{"op":"budget","daily_budget_inr":int}\n'
        '{"op":"replan","reason":"rain|late|closed","day_number":int,"delay_minutes":int}\n'
        '{"op":"remove","day_number":int,"place_name":str}\n'
        '{"op":"replace_outdoor","day_number":int,"target_category":"museum|temple|fort"}\n'
        '{"op":"lock","day_number":int,"place_name":str}\n'
        '{"op":"add","day_number":int,"place_name":str}\n'
        f"Current days:\n" + "\n".join(stops_summary)
    )
    try:
        url = settings.llm_base_url.rstrip("/") + "/chat/completions"
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(
                url,
                headers={
                    "Authorization": f"Bearer {settings.llm_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.llm_model,
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": message},
                    ],
                },
            )
            resp.raise_for_status()
            return json.loads(resp.json()["choices"][0]["message"]["content"])
    except Exception as exc:
        logger.warning("Chat edit LLM fallback (%s)", type(exc).__name__)
        return None


def apply_chat_edit(
    *,
    plan: TripPlan,
    message: str,
    all_places: list[Place],
    city_cfg: CityConfig,
    settings: Settings | None = None,
) -> ChatEditResponse:
    """Interpret natural-language edit requests via strict validated planner tools."""
    cfg_settings = settings or get_settings()
    day_num = _extract_day_number(message, len(plan.days))
    msg_l = message.lower()
    used_llm = False

    day_stops = plan.days[day_num - 1].stops
    day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]
    all_attractions = [p for p in all_places if p.category == PlaceCategory.ATTRACTION]
    scheduled_ids = {
        s.place.place_id
        for d in plan.days
        for s in d.stops
        if s.role == StopRole.ATTRACTION
    }

    # Optional structured LLM intent (still executed strictly through deterministic tools below)
    intent = _llm_extract_edit_intent(message, plan, cfg_settings)
    if isinstance(intent, dict) and intent.get("op"):
        used_llm = True
        op = str(intent.get("op"))
        day_num = max(1, min(len(plan.days), int(intent.get("day_number") or day_num)))
        day_stops = plan.days[day_num - 1].stops
        day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]
    else:
        op = ""

    ops_done: list[str] = []
    updated_plan = plan

    # 1. Replace a museum/stop with an outdoor experience (prompt §11 canonical example!)
    wants_replace = op == "replace_outdoor" or (
        any(w in msg_l for w in ("replace", "swap", "switch", "change"))
        and any(w in msg_l for w in ("museum", "fort", "temple", "outdoor", "garden", "park", "viewpoint"))
    )
    wants_less_tiring = (
        op == "pace"
        or any(
            w in msg_l
            for w in (
                "less tiring",
                "lighter",
                "light",
                "slower",
                "slow down",
                "relax",
                "relaxed",
                "too packed",
                "heavy",
                "easier",
                "chill",
                "fewer stops",
            )
        )
    )

    if wants_less_tiring:
        if any(w in msg_l for w in ("packed", "faster", "more stops")):
            target_pace = TripPace.PACKED
        elif any(w in msg_l for w in ("moderate", "balanced")):
            target_pace = TripPace.MODERATE
        else:
            target_pace = TripPace.RELAXED

        updated_plan = apply_plan_edit(
            plan=updated_plan,
            req=PlanEditRequest(
                action=PlanEditAction.UPDATE_PREFERENCES,
                day_number=day_num,
                pace=target_pace,
            ),
            all_places=all_places,
            city_cfg=city_cfg,
        )
        ops_done.append(f"Adjusted overall trip pace to '{target_pace.value}' for lighter daily pacing")
        # Refresh day_stops after pace edit if another sub-request also exists
        day_stops = updated_plan.days[day_num - 1].stops
        day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]
        scheduled_ids = {
            s.place.place_id
            for d in updated_plan.days
            for s in d.stops
            if s.role == StopRole.ATTRACTION
        }

    if wants_replace and day_attractions:
        old_target = None
        if "museum" in msg_l or (isinstance(intent, dict) and intent.get("target_category") == "museum"):
            old_target = next((p for p in day_attractions if p.subcategory == "museum"), None)
        if old_target is None:
            old_target = _find_place_in_text(message, day_attractions) or day_attractions[-1]

        want_outdoor = "outdoor" in msg_l or "garden" in msg_l or "park" in msg_l or "viewpoint" in msg_l
        want_fort = "fort" in msg_l or "palace" in msg_l
        candidates = [
            p
            for p in all_attractions
            if p.place_id not in scheduled_ids
            and (not want_outdoor or p.indoor_outdoor in {IndoorOutdoor.OUTDOOR, IndoorOutdoor.MIXED})
            and (not want_fort or p.subcategory == "fort_palace")
        ]
        candidates.sort(key=lambda p: (-p.popularity_rank_score, p.place_id))
        swapped = False
        for cand in candidates[:12]:
            try:
                updated_plan = swap_attraction_in_plan(
                    plan=updated_plan,
                    day_number=day_num,
                    old_place_id=old_target.place_id,
                    new_place=cand,
                    all_places=all_places,
                    city_cfg=city_cfg,
                )
                ops_done.append(f"Replaced '{old_target.name}' with '{cand.name}' on Day {day_num}")
                swapped = True
                break
            except ValueError:
                continue
        if not swapped and "museum" in msg_l:
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.REMOVE_STOP,
                    day_number=day_num,
                    place_id=old_target.place_id,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Removed '{old_target.name}' on Day {day_num} to lighten schedule")

    # 2. Explicit add / remove / lock / unlock / replan / budget requests
    if not ops_done or (not wants_replace and not wants_less_tiring):
        if m_budget := _BUDGET_RE.search(message):
            new_b = max(500, int(m_budget.group(1)))
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.UPDATE_PREFERENCES,
                    day_number=day_num,
                    daily_budget_inr=new_b,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Updated daily budget to ₹{new_b:,}/day")
        elif any(w in msg_l for w in ("rain", "rainy", "indoor")):
            res = replan_day_in_plan(
                plan=updated_plan,
                req=ReplanRequest(day_number=day_num, reason=ReplanReason.RAIN),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            updated_plan = res.plan
            ops_done.extend(res.changes_made)
        elif any(w in msg_l for w in ("late", "delay", "overslept")):
            res = replan_day_in_plan(
                plan=updated_plan,
                req=ReplanRequest(day_number=day_num, reason=ReplanReason.LATE, delay_minutes=90),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            updated_plan = res.plan
            ops_done.extend(res.changes_made)
        elif any(w in msg_l for w in ("remove", "drop", "skip", "delete")) and day_attractions:
            target = _find_place_in_text(message, day_attractions) or day_attractions[-1]
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.REMOVE_STOP,
                    day_number=day_num,
                    place_id=target.place_id,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Removed '{target.name}' from Day {day_num}")
        elif "lock" in msg_l and day_attractions:
            target = _find_place_in_text(message, day_attractions) or day_attractions[0]
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.LOCK_STOP,
                    day_number=day_num,
                    place_id=target.place_id,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Locked '{target.name}' on Day {day_num}")
        elif any(w in msg_l for w in ("add", "include")):
            cand = _find_place_in_text(
                message,
                [p for p in all_attractions if p.place_id not in scheduled_ids],
            )
            if cand is None:
                raise ValueError(
                    "Could not find that specific attraction in this city's verified/curated catalog."
                )
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.ADD_STOP,
                    day_number=day_num,
                    place_id=cand.place_id,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Added '{cand.name}' to Day {day_num}")

    if not ops_done:
        raise ValueError(
            "Try asking to change pace (e.g. 'make Day 2 relaxed'), swap a stop ('replace museum with outdoor viewpoint'), adjust budget ('set budget to ₹5000'), or adapt for rain/delays."
        )

    summary = "Done! " + "; ".join(ops_done) + ". Schedule, travel gaps, and budget were re-validated."
    return ChatEditResponse(
        plan=updated_plan,
        assistant_summary=summary,
        operations_applied=ops_done,
        used_llm=used_llm,
    )
