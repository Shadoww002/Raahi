"""Golden persona quality evaluations, parser edge cases, editing, weekday closures & chat-edit tests."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.settings import Settings
from app.llm.profile_parser import parse_profile_rule_based
from app.main import create_app
from app.models.place import Place, PlaceCategory
from app.models.plan import StopRole
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    SeasonPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
    VibeTag,
)
from app.planner.engine import generate_itinerary
from app.planner.quality_eval import evaluate_itinerary_quality
from app.services.place_loader import load_places


def test_parser_family_math_negation_and_diet_separation() -> None:
    fam = parse_profile_rule_based(
        "4 days in Jaipur for 2 parents, 2 children and 2 grandparents, temples, pure veg food, safe trip"
    )
    assert fam.profile.group_type == TravelGroupType.FAMILY
    assert fam.profile.group_size == 6
    assert fam.profile.adults_count == 2
    assert fam.profile.children_count == 2
    assert fam.profile.seniors_count == 2
    assert fam.profile.has_kids is True
    assert fam.profile.has_seniors is True
    assert fam.profile.diet == DietPreference.VEG
    assert fam.profile.safety_priority is True
    assert VibeTag.SPIRITUAL in fam.profile.vibes

    student = parse_profile_rule_based(
        "I am a student planning a 3 day Jaipur trip with budget ₹6000, love forts and street food, no nightlife"
    )
    assert student.profile.visitor_type == "student"
    assert student.profile.duration_days == 3
    assert student.profile.total_budget_inr == 6000
    assert VibeTag.HERITAGE in student.profile.vibes
    assert VibeTag.FOOD in student.profile.vibes
    assert VibeTag.NIGHTLIFE not in student.profile.vibes


def test_golden_persona_quality_across_five_rajasthan_cities() -> None:
    personas = [
        (
            "jaipur",
            TripProfileInput(
                city_id="jaipur",
                duration_days=3,
                group_type=TravelGroupType.SOLO,
                group_size=1,
                visitor_type="student",
                budget_tier=BudgetTierPref.BUDGET,
                daily_budget_inr=2000,
                vibes=[VibeTag.HERITAGE, VibeTag.FOOD],
                pace=TripPace.MODERATE,
            ),
            {"Amber Fort", "Hawa Mahal", "City Palace", "Jantar Mantar", "Nahargarh Fort", "Jaigarh Fort"},
        ),
        (
            "udaipur",
            TripProfileInput(
                city_id="udaipur",
                duration_days=2,
                group_type=TravelGroupType.COUPLE,
                group_size=2,
                budget_tier=BudgetTierPref.MID,
                daily_budget_inr=8500,
                vibes=[VibeTag.HERITAGE, VibeTag.NATURE, VibeTag.FOOD],
                pace=TripPace.MODERATE,
            ),
            {"City Palace", "Ambrai Ghat", "Bagore-ki-Haveli", "Saheliyon-Ki-Bari"},
        ),
        (
            "jodhpur",
            TripProfileInput(
                city_id="jodhpur",
                duration_days=2,
                group_type=TravelGroupType.SOLO,
                group_size=1,
                safety_priority=True,
                budget_tier=BudgetTierPref.MID,
                daily_budget_inr=4500,
                vibes=[VibeTag.HERITAGE, VibeTag.SHOPPING],
                pace=TripPace.MODERATE,
            ),
            {"Mehrangarh Fort", "Jaswant Thada", "Umaid Bhawan Palace", "Clock Tower & Sardar Market"},
        ),
        (
            "jaisalmer",
            TripProfileInput(
                city_id="jaisalmer",
                duration_days=2,
                group_type=TravelGroupType.COUPLE,
                group_size=2,
                budget_tier=BudgetTierPref.MID,
                daily_budget_inr=7000,
                vibes=[VibeTag.HERITAGE, VibeTag.PHOTOGRAPHY],
            ),
            {"Jaisalmer Fort", "Patwon Ki Haveli", "Vyas Chhatri"},
        ),
        (
            "pushkar",
            TripProfileInput(
                city_id="pushkar",
                duration_days=2,
                group_type=TravelGroupType.COUPLE,
                group_size=2,
                budget_tier=BudgetTierPref.MID,
                daily_budget_inr=6500,
                vibes=[VibeTag.SPIRITUAL, VibeTag.HERITAGE],
            ),
            {"Brahma Temple", "Savitri Temple", "Varaha Temple"},
        ),
    ]

    for city_id, prof, expected_pool in personas:
        places = load_places(city_id)
        cfg = load_city_config(city_id)
        plan = generate_itinerary(places=places, profile=prof, city_cfg=cfg)
        assert plan.validation.passed, f"{city_id} validation failed: {plan.validation.violations}"
        eval_res = evaluate_itinerary_quality(plan)
        assert eval_res.passed, f"{city_id} quality issues: {eval_res.issues}"

        scheduled_names = {
            s.place.name
            for d in plan.days
            for s in d.stops
            if s.role == StopRole.ATTRACTION
        }
        assert scheduled_names & expected_pool, f"{city_id} missing expected flagships: got {scheduled_names}"


def test_weekday_closure_is_respected_in_planner_and_validator() -> None:
    places = load_places("jaipur")
    cfg = load_city_config("jaipur")
    # Pick Amber Fort and mark closed on Tuesday (weekday=1), schedule starting Tuesday 2026-12-08
    patched: list[Place] = []
    amber_id = ""
    for p in places:
        if p.name == "Amber Fort" and p.category == PlaceCategory.ATTRACTION:
            amber_id = p.place_id
            patched.append(p.model_copy(update={"closed_weekdays": [1]}))
        else:
            patched.append(p)
    assert amber_id

    profile = TripProfileInput(
        city_id="jaipur",
        duration_days=2,
        start_date="2026-12-08",  # Tuesday
        end_date="2026-12-09",    # Wednesday
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=8000,
        vibes=[VibeTag.HERITAGE],
        season=SeasonPref.SUMMER,
    )
    plan = generate_itinerary(places=patched, profile=profile, city_cfg=cfg)
    assert plan.validation.passed
    assert plan.days[0].date_iso == "2026-12-08"
    assert plan.days[0].weekday_label == "Tue"
    day1_ids = {s.place.place_id for s in plan.days[0].stops}
    assert amber_id not in day1_ids


def test_user_edit_actions_and_conversational_chat_edit_api(tmp_path: Path) -> None:
    db_file = tmp_path / "b2_edit.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={"name": "Editor Tester"}).status_code == 200
        gen = client.post(
            "/api/plans/generate",
            json={
                "city_id": "jaipur",
                "profile": {
                    "city_id": "jaipur",
                    "duration_days": 2,
                    "daily_budget_inr": 8000,
                    "vibes": ["heritage", "art_culture", "nature"],
                    "pace": "moderate",
                },
                "save": True,
            },
        )
        assert gen.status_code == 200
        plan = gen.json()
        plan_id = plan["plan_id"]
        day1_attrs = [s for s in plan["days"][0]["stops"] if s["role"] == "attraction"]
        first_id = day1_attrs[0]["place"]["place_id"]

        # 1. Lock first stop & mark arrived
        lock_res = client.post(
            f"/api/plans/{plan_id}/edit",
            json={"action": "lock_stop", "day_number": 1, "place_id": first_id},
        )
        assert lock_res.status_code == 200
        locked_stop = next(s for s in lock_res.json()["days"][0]["stops"] if s["place"]["place_id"] == first_id)
        assert locked_stop["locked"] is True

        status_res = client.post(
            f"/api/plans/{plan_id}/edit",
            json={"action": "set_stop_status", "day_number": 1, "place_id": first_id, "status": "arrived"},
        )
        assert status_res.status_code == 200

        # 2. Regenerate unlocked keeps locked first stop intact
        regen_res = client.post(
            f"/api/plans/{plan_id}/edit",
            json={"action": "regenerate_unlocked", "day_number": 1},
        )
        assert regen_res.status_code == 200
        assert any(
            s["place"]["place_id"] == first_id and s["locked"] is True
            for s in regen_res.json()["days"][0]["stops"]
        )

        # 3. Reorder or remove & conversational chat-edit
        chat_res = client.post(
            f"/api/plans/{plan_id}/chat-edit",
            json={"message": "Make Day 2 less tiring and replace museum with an outdoor viewpoint"},
        )
        assert chat_res.status_code == 200
        chat_body = chat_res.json()
        assert chat_body["operations_applied"]
        assert chat_body["plan"]["validation"]["passed"] is True
        assert chat_body["plan"]["profile_used"]["pace"] == "relaxed"

        lighter_res = client.post(
            f"/api/plans/{plan_id}/chat-edit",
            json={"message": "Make Day 2 lighter"},
        )
        assert lighter_res.status_code == 200
        assert lighter_res.json()["plan"]["profile_used"]["pace"] == "relaxed"

        # 4. Undo works cleanly
        undo_res = client.post(f"/api/plans/{plan_id}/undo")
        assert undo_res.status_code == 200
