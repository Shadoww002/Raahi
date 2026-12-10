"""Validated conversational itinerary editor calling existing deterministic planner operations.

AI/NL extracts only structured operation intents; all mutations pass through
apply_plan_edit / replan_day_in_plan / swap_attraction_in_plan and re-validate.
Locked stops are always respected and never silently removed.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.config.city_loader import CityConfig
from app.config.settings import Settings, get_settings
from app.core.logging import get_logger
from app.models.place import BestTimeOfDay, IndoorOutdoor, Place, PlaceCategory
from app.models.plan import (
    ChatEditResponse,
    PlanEditAction,
    PlanEditRequest,
    ReplanReason,
    ReplanRequest,
    StopRole,
    TripPlan,
)
from app.models.profile import TripPace, VibeTag
from app.planner.editor import apply_plan_edit, build_plan_change_diff
from app.planner.engine import swap_attraction_in_plan
from app.planner.replanner import replan_day_in_plan
from app.services.geo import haversine_km

logger = get_logger("llm.chat_editor")

_DAY_RE = re.compile(
    r"\bday\s*(\d{1,2})\b|\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\s+day\b",
    re.IGNORECASE,
)
_ORDINAL_DAY = {
    "first": 1, "1st": 1,
    "second": 2, "2nd": 2,
    "third": 3, "3rd": 3,
    "fourth": 4, "4th": 4,
    "fifth": 5, "5th": 5,
}
_BUDGET_RE = re.compile(r"(?:₹|rs\.?|inr|budget(?:\s+to)?)\s*(\d{3,6})\b", re.IGNORECASE)
_LOCK_FIRST_RE = re.compile(
    r"\b(?:keep|lock|freeze)\s+(?:the\s+)?first\s+(two|three|one|1|2|3)\s+(?:stops?|places?|activities?)",
    re.IGNORECASE,
)
_WORD_NUM = {"one": 1, "1": 1, "two": 2, "2": 2, "three": 3, "3": 3}


def _extract_day_number(msg: str, total_days: int, active_day_number: int = 1) -> int:
    msg_l = msg.lower()
    m = _DAY_RE.search(msg)
    if m:
        if m.group(1):
            d = int(m.group(1))
        else:
            d = _ORDINAL_DAY.get(m.group(2).lower(), active_day_number)
        return max(1, min(total_days, d))
    if "tomorrow" in msg_l or "next day" in msg_l:
        return max(1, min(total_days, active_day_number + 1))
    return max(1, min(total_days, active_day_number))


def _has_phrase(msg_l: str, *phrases: str) -> bool:
    return any(re.search(rf"\b{re.escape(ph)}\b", msg_l) for ph in phrases)


def _find_place_in_text(msg: str, candidates: list[Place]) -> Place | None:
    msg_l = msg.lower()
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
        '{"op":"lock_first","day_number":int,"count":int}\n'
        '{"op":"move_evening","day_number":int,"place_name":str}\n'
        '{"op":"reduce_travel","day_number":int}\n'
        '{"op":"add","day_number":int,"place_name":str}\n'
        "Current days:\n" + "\n".join(stops_summary)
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


def _pick_unlocked_target(day_stops: list[Any], place_in_msg: Place | None = None, preferred_subcat: str | None = None) -> Place | None:
    attr_stops = [s for s in day_stops if s.role == StopRole.ATTRACTION]
    if place_in_msg is not None:
        matched = next((s for s in attr_stops if s.place.place_id == place_in_msg.place_id), None)
        if matched is not None and not matched.locked:
            return matched.place
        if matched is not None and matched.locked:
            raise ValueError(f"'{matched.place.name}' is locked. Unlock it first before modifying it.")
    unlocked = [s.place for s in attr_stops if not s.locked]
    if preferred_subcat:
        sub_match = next((p for p in unlocked if p.subcategory == preferred_subcat), None)
        if sub_match is not None:
            return sub_match
    return unlocked[-1] if unlocked else None


def apply_chat_edit(
    *,
    plan: TripPlan,
    message: str,
    all_places: list[Place],
    city_cfg: CityConfig,
    active_day_number: int = 1,
    preview_only: bool = False,
    settings: Settings | None = None,
) -> ChatEditResponse:
    """Interpret natural-language edit requests via strict validated planner tools."""
    cfg_settings = settings or get_settings()
    day_num = _extract_day_number(message, len(plan.days), active_day_number)
    msg_l = message.lower()
    used_llm = False

    day_stops = plan.days[day_num - 1].stops
    day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]
    all_attractions = [p for p in all_places if p.category == PlaceCategory.ATTRACTION]
    all_food = [p for p in all_places if p.category == PlaceCategory.FOOD]
    scheduled_ids = {
        s.place.place_id
        for d in plan.days
        for s in d.stops
        if s.role == StopRole.ATTRACTION
    }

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

    # 1. Keep / lock first N stops unchanged
    m_lock_first = _LOCK_FIRST_RE.search(message)
    if op == "lock_first" or m_lock_first:
        count = (
            int(intent.get("count", 2))
            if op == "lock_first" and isinstance(intent, dict)
            else _WORD_NUM.get(m_lock_first.group(1).lower(), 2)
        )
        locked_names: list[str] = []
        for p in day_attractions[:count]:
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.LOCK_STOP,
                    day_number=day_num,
                    place_id=p.place_id,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            locked_names.append(p.name)
        if locked_names:
            ops_done.append(f"Locked first {len(locked_names)} stop(s) on Day {day_num}: {', '.join(locked_names)}")
        day_stops = updated_plan.days[day_num - 1].stops
        day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]

    # 2. Replace stop (outdoor / nearby / named)
    wants_replace = op == "replace_outdoor" or (
        _has_phrase(msg_l, "replace", "swap", "switch", "change")
        and _has_phrase(msg_l, "museum", "fort", "temple", "outdoor", "garden", "park", "viewpoint", "nearby", "stop", "attraction", "this")
    )
    wants_less_tiring = op == "pace" or _has_phrase(
        msg_l,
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
        day_stops = updated_plan.days[day_num - 1].stops
        day_attractions = [s.place for s in day_stops if s.role == StopRole.ATTRACTION]
        scheduled_ids = {
            s.place.place_id
            for d in updated_plan.days
            for s in d.stops
            if s.role == StopRole.ATTRACTION
        }

    if wants_replace and day_attractions:
        preferred_subcat = (
            "museum"
            if ("museum" in msg_l or (isinstance(intent, dict) and intent.get("target_category") == "museum"))
            else None
        )
        named_target = _find_place_in_text(message, day_attractions)
        old_target = _pick_unlocked_target(day_stops, place_in_msg=named_target, preferred_subcat=preferred_subcat)
        if old_target is None:
            raise ValueError(f"All stops on Day {day_num} are locked. Unlock one stop to replace it.")

        want_outdoor = any(w in msg_l for w in ("outdoor", "garden", "park", "viewpoint", "sunset"))
        want_fort = "fort" in msg_l or "palace" in msg_l
        want_nearby = "nearby" in msg_l or "closer" in msg_l
        anchor = old_target
        candidates = [
            p
            for p in all_attractions
            if p.place_id not in scheduled_ids
            and (not want_outdoor or p.indoor_outdoor in {IndoorOutdoor.OUTDOOR, IndoorOutdoor.MIXED})
            and (not want_fort or p.subcategory == "fort_palace")
        ]
        if want_nearby:
            candidates.sort(
                key=lambda p: (
                    haversine_km(anchor.lat, anchor.lon, p.lat, p.lon),
                    -p.popularity_rank_score,
                    p.place_id,
                )
            )
        else:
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

    # 3. Reduce travel time / Move to evening / Add food / Sunset / Explicit Add-Remove-Lock-Budget-Replan
    if not ops_done or (not wants_replace and not wants_less_tiring and not m_lock_first):
        if op == "reduce_travel" or any(w in msg_l for w in ("reduce travel", "less travel", "too much travel", "closer")):
            if len(day_attractions) >= 2:
                stay = updated_plan.base_stay
                cur_lat, cur_lon = stay.lat, stay.lon
                remaining = list(day_attractions)
                ordered_ids: list[str] = []
                while remaining:
                    nxt = min(remaining, key=lambda p: haversine_km(cur_lat, cur_lon, p.lat, p.lon))
                    ordered_ids.append(nxt.place_id)
                    cur_lat, cur_lon = nxt.lat, nxt.lon
                    remaining.remove(nxt)
                if ordered_ids != [p.place_id for p in day_attractions]:
                    try:
                        updated_plan = apply_plan_edit(
                            plan=updated_plan,
                            req=PlanEditRequest(
                                action=PlanEditAction.REORDER_STOPS,
                                day_number=day_num,
                                ordered_place_ids=ordered_ids,
                            ),
                            all_places=all_places,
                            city_cfg=city_cfg,
                        )
                        ops_done.append(f"Reordered Day {day_num} stops into a shorter travel sequence")
                    except ValueError:
                        pass
                if not ops_done and len(day_attractions) >= 2:
                    # Drop the furthest unlocked outlier stop to meaningfully cut transit
                    unlocked_stops = [
                        s.place
                        for s in updated_plan.days[day_num - 1].stops
                        if s.role == StopRole.ATTRACTION and not s.locked
                    ]
                    if unlocked_stops:
                        furthest = max(
                            unlocked_stops,
                            key=lambda p: haversine_km(updated_plan.base_stay.lat, updated_plan.base_stay.lon, p.lat, p.lon),
                        )
                        updated_plan = apply_plan_edit(
                            plan=updated_plan,
                            req=PlanEditRequest(
                                action=PlanEditAction.REMOVE_STOP,
                                day_number=day_num,
                                place_id=furthest.place_id,
                            ),
                            all_places=all_places,
                            city_cfg=city_cfg,
                        )
                        ops_done.append(f"Removed distant stop '{furthest.name}' on Day {day_num} to cut travel time")

        elif op == "move_evening" or ("move" in msg_l and "evening" in msg_l and len(day_attractions) >= 2):
            target = _find_place_in_text(message, day_attractions) or day_attractions[0]
            reordered = [p.place_id for p in day_attractions if p.place_id != target.place_id] + [target.place_id]
            updated_plan = apply_plan_edit(
                plan=updated_plan,
                req=PlanEditRequest(
                    action=PlanEditAction.REORDER_STOPS,
                    day_number=day_num,
                    ordered_place_ids=reordered,
                ),
                all_places=all_places,
                city_cfg=city_cfg,
            )
            ops_done.append(f"Moved '{target.name}' to the late-afternoon/evening slot on Day {day_num}")

        elif m_budget := _BUDGET_RE.search(message):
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
            preferred_subcat = "museum" if "museum" in msg_l else None
            named_target = _find_place_in_text(message, day_attractions)
            target = _pick_unlocked_target(day_stops, place_in_msg=named_target, preferred_subcat=preferred_subcat)
            if target is None:
                raise ValueError(f"All stops on Day {day_num} are locked. Unlock one first to remove it.")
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

        elif any(w in msg_l for w in ("food", "culinary", "street food")) and any(
            w in msg_l for w in ("more", "add", "experience")
        ):
            new_vibes = list(dict.fromkeys([*updated_plan.profile_used.vibes, VibeTag.FOOD]))
            new_prof = updated_plan.profile_used.model_copy(update={"vibes": new_vibes})
            # Swap lunch or dinner on target day with a top local food venue if possible, or add food-tagged attraction
            used_food = {
                s.place.place_id
                for d in updated_plan.days
                for s in d.stops
                if s.role in {StopRole.LUNCH, StopRole.DINNER}
            }
            cands = [
                f
                for f in all_food
                if f.place_id not in used_food and not f.is_chain
            ]
            cands.sort(key=lambda p: (-p.popularity_rank_score, p.place_id))
            anchor_stop = next(
                (s for s in updated_plan.days[day_num - 1].stops if s.role == StopRole.DINNER),
                None,
            )
            swapped_food = False
            if anchor_stop and cands:
                for cand in cands[:8]:
                    try:
                        updated_plan = swap_attraction_in_plan(
                            plan=updated_plan,
                            day_number=day_num,
                            old_place_id=anchor_stop.place.place_id,
                            new_place=cand,
                            all_places=all_places,
                            city_cfg=city_cfg,
                        )
                        ops_done.append(f"Upgraded Day {day_num} food stop to local favourite '{cand.name}'")
                        swapped_food = True
                        break
                    except ValueError:
                        continue
            if not swapped_food:
                updated_plan = updated_plan.model_copy(update={"profile_used": new_prof})
                ops_done.append("Prioritized local food experiences in your trip profile")

        elif any(w in msg_l for w in ("add", "include")):
            cand = _find_place_in_text(
                message,
                [p for p in all_attractions if p.place_id not in scheduled_ids],
            )
            if cand is None and any(w in msg_l for w in ("sunset", "viewpoint", "scenic")):
                sunset_cands = [
                    p
                    for p in all_attractions
                    if p.place_id not in scheduled_ids
                    and (
                        p.subcategory == "viewpoint"
                        or p.is_evening_experience
                        or p.best_time_of_day in {BestTimeOfDay.EVENING, BestTimeOfDay.NIGHT}
                        or "sunset" in (p.short_description + " " + p.name).lower()
                    )
                ]
                sunset_cands.sort(key=lambda p: (-p.popularity_rank_score, p.place_id))
                for sc in sunset_cands[:10]:
                    try:
                        updated_plan = apply_plan_edit(
                            plan=updated_plan,
                            req=PlanEditRequest(
                                action=PlanEditAction.ADD_STOP,
                                day_number=day_num,
                                place_id=sc.place_id,
                            ),
                            all_places=all_places,
                            city_cfg=city_cfg,
                        )
                        cand = sc
                        break
                    except ValueError:
                        continue
            if cand is None:
                raise ValueError(
                    "Could not find a fitting spot in this city's catalog without breaking day timings."
                )
            if not ops_done:
                if cand.place_id not in {s.place.place_id for s in updated_plan.days[day_num - 1].stops}:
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
            "Try asking to change pace (e.g. 'make tomorrow less tiring'), keep stops ('keep the first two stops unchanged'), add a sunset viewpoint, reduce travel time, or adapt for rain."
        )

    diff = build_plan_change_diff(plan, updated_plan, applied=not preview_only)
    prefix = "Preview ready — confirm to apply: " if preview_only else "Done! "
    summary = prefix + "; ".join(ops_done) + "."
    return ChatEditResponse(
        plan=updated_plan,
        assistant_summary=summary,
        operations_applied=ops_done,
        used_llm=used_llm,
        pending_confirmation=preview_only,
        preview_diff=diff,
    )
