"""Tests for Milestone 3 deterministic itinerary planner, validator (20+ profiles), and API."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.planner_config import load_planner_config
from app.config.settings import Settings
from app.main import create_app
from app.models.place import MobilityAccess
from app.models.plan import StopRole
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    SeasonPref,
    StayTierPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
    VibeTag,
)
from app.planner.engine import generate_itinerary
from app.planner.validator import validate_plan
from app.services.place_loader import load_places
from app.services.routing import fetch_osrm_route_leg

# 20 diverse profiles required by AGENTS.md Milestone 3 gate
TWENTY_PROFILES: list[tuple[str, TripProfileInput]] = [
    (
        "01-family-seniors-relaxed-veg",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.FAMILY,
            group_size=4,
            has_seniors=True,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=12000,
            vibes=[VibeTag.HERITAGE, VibeTag.SPIRITUAL],
            pace=TripPace.RELAXED,
            mobility=MobilityNeed.ACCESSIBLE,
            diet=DietPreference.VEG,
            stay_tier=StayTierPref.HERITAGE_HAVELI,
        ),
    ),
    (
        "02-solo-backpacker-tight-budget",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            budget_tier=BudgetTierPref.BUDGET,
            daily_budget_inr=1350,
            vibes=[VibeTag.PHOTOGRAPHY, VibeTag.SHOPPING],
            pace=TripPace.PACKED,
            mobility=MobilityNeed.ACTIVE,
            stay_tier=StayTierPref.HOSTEL,
        ),
    ),
    (
        "03-friends-nightlife-luxury",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.GROUP,
            group_size=4,
            budget_tier=BudgetTierPref.LUXURY,
            daily_budget_inr=38000,
            vibes=[VibeTag.NIGHTLIFE, VibeTag.FOOD],
            pace=TripPace.MODERATE,
            diet=DietPreference.NON_VEG,
            stay_tier=StayTierPref.LUXURY,
        ),
    ),
    (
        "04-spiritual-jain-couple",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=7000,
            vibes=[VibeTag.SPIRITUAL, VibeTag.NATURE],
            pace=TripPace.RELAXED,
            diet=DietPreference.JAIN,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "05-tight-budget-couple-3days",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.BUDGET,
            daily_budget_inr=2600,
            vibes=[VibeTag.HERITAGE, VibeTag.FOOD],
            pace=TripPace.MODERATE,
            stay_tier=StayTierPref.BUDGET,
        ),
    ),
    (
        "06-family-with-kids-accessible",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.FAMILY,
            group_size=4,
            has_kids=True,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=10000,
            vibes=[VibeTag.NATURE, VibeTag.ART_CULTURE],
            pace=TripPace.RELAXED,
            mobility=MobilityNeed.ACCESSIBLE,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "07-1day-packed-solo-heritage",
        TripProfileInput(
            duration_days=1,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=4500,
            vibes=[VibeTag.HERITAGE, VibeTag.SHOPPING, VibeTag.PHOTOGRAPHY],
            pace=TripPace.PACKED,
            mobility=MobilityNeed.ACTIVE,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "08-4day-couple-honeymoon-haveli",
        TripProfileInput(
            duration_days=4,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.LUXURY,
            daily_budget_inr=20000,
            vibes=[VibeTag.HERITAGE, VibeTag.FOOD, VibeTag.PHOTOGRAPHY],
            pace=TripPace.RELAXED,
            stay_tier=StayTierPref.HERITAGE_HAVELI,
            season=SeasonPref.WINTER,
        ),
    ),
    (
        "09-5day-solo-art-vegan",
        TripProfileInput(
            duration_days=5,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=4200,
            vibes=[VibeTag.ART_CULTURE, VibeTag.FOOD],
            pace=TripPace.MODERATE,
            diet=DietPreference.VEGAN,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "10-summer-family-indoor-preference",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.FAMILY,
            group_size=3,
            has_seniors=True,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=9000,
            vibes=[VibeTag.ART_CULTURE, VibeTag.HERITAGE],
            pace=TripPace.RELAXED,
            mobility=MobilityNeed.ACCESSIBLE,
            season=SeasonPref.SUMMER,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "11-monsoon-friends-6pax",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.GROUP,
            group_size=6,
            budget_tier=BudgetTierPref.BUDGET,
            daily_budget_inr=9500,
            vibes=[VibeTag.NATURE, VibeTag.FOOD],
            pace=TripPace.PACKED,
            mobility=MobilityNeed.ACTIVE,
            season=SeasonPref.MONSOON,
            stay_tier=StayTierPref.HOSTEL,
        ),
    ),
    (
        "12-post-monsoon-photography-couple",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=8000,
            vibes=[VibeTag.PHOTOGRAPHY, VibeTag.NATURE, VibeTag.HERITAGE],
            pace=TripPace.MODERATE,
            season=SeasonPref.POST_MONSOON,
            stay_tier=StayTierPref.HERITAGE_HAVELI,
        ),
    ),
    (
        "13-solo-spiritual-early-temples",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            budget_tier=BudgetTierPref.BUDGET,
            daily_budget_inr=1600,
            vibes=[VibeTag.SPIRITUAL],
            pace=TripPace.RELAXED,
            diet=DietPreference.VEG,
            stay_tier=StayTierPref.BUDGET,
        ),
    ),
    (
        "14-group-shopping-bazaars",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.GROUP,
            group_size=4,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=14000,
            vibes=[VibeTag.SHOPPING, VibeTag.FOOD],
            pace=TripPace.MODERATE,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "15-luxury-couple-weekend",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.LUXURY,
            daily_budget_inr=25000,
            vibes=[VibeTag.HERITAGE, VibeTag.NIGHTLIFE],
            pace=TripPace.MODERATE,
            stay_tier=StayTierPref.LUXURY,
        ),
    ),
    (
        "16-budget-friends-hostel-3days",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.GROUP,
            group_size=3,
            budget_tier=BudgetTierPref.BUDGET,
            daily_budget_inr=4200,
            vibes=[VibeTag.HERITAGE, VibeTag.FOOD, VibeTag.NIGHTLIFE],
            pace=TripPace.PACKED,
            stay_tier=StayTierPref.HOSTEL,
        ),
    ),
    (
        "17-senior-solo-heritage-easy",
        TripProfileInput(
            duration_days=2,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            has_seniors=True,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=5000,
            vibes=[VibeTag.HERITAGE, VibeTag.SPIRITUAL],
            pace=TripPace.RELAXED,
            mobility=MobilityNeed.ACCESSIBLE,
            diet=DietPreference.VEG,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "18-foodie-couple-moderate",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.COUPLE,
            group_size=2,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=7500,
            vibes=[VibeTag.FOOD, VibeTag.SHOPPING],
            pace=TripPace.MODERATE,
            diet=DietPreference.NON_VEG,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "19-family-packed-grandparents-kids",
        TripProfileInput(
            duration_days=3,
            group_type=TravelGroupType.FAMILY,
            group_size=5,
            has_seniors=True,
            has_kids=True,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=16000,
            vibes=[VibeTag.HERITAGE, VibeTag.NATURE, VibeTag.FOOD],
            pace=TripPace.PACKED,
            mobility=MobilityNeed.ACCESSIBLE,
            diet=DietPreference.VEG,
            stay_tier=StayTierPref.MID,
        ),
    ),
    (
        "20-4day-solo-all-round-mid",
        TripProfileInput(
            duration_days=4,
            group_type=TravelGroupType.SOLO,
            group_size=1,
            budget_tier=BudgetTierPref.MID,
            daily_budget_inr=4500,
            vibes=[VibeTag.HERITAGE, VibeTag.FOOD, VibeTag.NATURE, VibeTag.ART_CULTURE],
            pace=TripPace.MODERATE,
            stay_tier=StayTierPref.HERITAGE_HAVELI,
        ),
    ),
]


@pytest.mark.parametrize("label,profile", TWENTY_PROFILES, ids=[p[0] for p in TWENTY_PROFILES])
def test_twenty_varied_profiles_pass_validator(label: str, profile: TripProfileInput) -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    plan = generate_itinerary(places=places, profile=profile, city_cfg=city_cfg)

    assert plan.validation.passed, f"{label} failed validation: {plan.validation.violations}"
    assert len(plan.days) == profile.duration_days
    for day in plan.days:
        roles = [s.role for s in day.stops]
        assert roles[0] == StopRole.STAY_START
        assert roles[-1] == StopRole.STAY_END
        assert StopRole.LUNCH in roles
        assert StopRole.DINNER in roles


def test_planner_is_strictly_deterministic() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    profile = TWENTY_PROFILES[0][1]

    plan_a = generate_itinerary(places=places, profile=profile, city_cfg=city_cfg)
    plan_b = generate_itinerary(places=places, profile=profile, city_cfg=city_cfg)
    assert plan_a.model_dump() == plan_b.model_dump()


def test_validator_catches_broken_constraints() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    profile = TWENTY_PROFILES[0][1]  # Accessible family + seniors + veg + mid budget
    valid_plan = generate_itinerary(places=places, profile=profile, city_cfg=city_cfg)

    # 1. Inject duplicate attraction across days
    day1_attr = next(s for s in valid_plan.days[0].stops if s.role == StopRole.ATTRACTION)
    broken_day2_stops = list(valid_plan.days[1].stops)
    for idx, s in enumerate(broken_day2_stops):
        if s.role == StopRole.ATTRACTION:
            broken_day2_stops[idx] = s.model_copy(update={"place": day1_attr.place})
            break
    bad_dup = valid_plan.model_copy(
        update={
            "days": [
                valid_plan.days[0],
                valid_plan.days[1].model_copy(update={"stops": broken_day2_stops}),
                valid_plan.days[2],
            ]
        }
    )
    res_dup = validate_plan(bad_dup, profile=profile)
    assert res_dup.passed is False
    assert any("duplicate attraction" in v.lower() for v in res_dup.violations)

    # 2. Inject steep climb for senior/accessible profile + departure past close_min
    steep_stops = list(valid_plan.days[0].stops)
    for idx, s in enumerate(steep_stops):
        if s.role == StopRole.ATTRACTION:
            steep_stops[idx] = s.model_copy(
                update={
                    "place": s.place.model_copy(update={"mobility_access": MobilityAccess.STEEP_CLIMB}),
                    "departure_min": s.close_min + 30,
                }
            )
            break
    bad_mob = valid_plan.model_copy(
        update={
            "days": [
                valid_plan.days[0].model_copy(
                    update={"stops": steep_stops, "estimated_total_inr": 999999}
                ),
                valid_plan.days[1],
                valid_plan.days[2],
            ]
        }
    )
    res_mob = validate_plan(bad_mob, profile=profile)
    assert res_mob.passed is False
    assert any("steep_climb" in v.lower() for v in res_mob.violations)
    assert any("after close" in v.lower() for v in res_mob.violations)
    assert any("budget cap" in v.lower() for v in res_mob.violations)


def test_routing_osrm_and_haversine_fallback() -> None:
    cfg = load_planner_config().routing

    # Fallback when OSRM fails
    with patch("app.services.routing.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.side_effect = RuntimeError("offline")
        leg = fetch_osrm_route_leg(26.9239, 75.8267, 26.9861, 75.8504, cfg)
        assert leg.travel_source == "haversine_estimate"
        assert leg.travel_is_estimate is True
        assert leg.distance_km > 6.0
        assert leg.travel_min >= 15

    # OSRM success returns real road geometry
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "routes": [
            {
                "distance": 9400.0,
                "duration": 1320.0,
                "geometry": {"coordinates": [[75.8267, 26.9239], [75.84, 26.95], [75.8504, 26.9861]]},
            }
        ]
    }
    mock_resp.raise_for_status.return_value = None
    with patch("app.services.routing.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.get.return_value = mock_resp
        leg_osrm = fetch_osrm_route_leg(26.9239, 75.8267, 26.9861, 75.8504, cfg)
        assert leg_osrm.travel_source == "osrm"
        assert leg_osrm.travel_is_estimate is False
        assert len(leg_osrm.geometry_coords) == 3


def test_plans_api_generate_fetch_and_swap(tmp_path: Path) -> None:
    db_file = tmp_path / "m3_plans.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        prof_res = client.post(
            "/api/profiles",
            json=TWENTY_PROFILES[0][1].model_dump(mode="json"),
        )
        assert prof_res.status_code == 201
        profile_id = prof_res.json()["profile_id"]

        gen_res = client.post(
            "/api/plans/generate",
            json={"city_id": "jaipur", "profile_id": profile_id, "use_osrm": False},
        )
        assert gen_res.status_code == 200
        plan = gen_res.json()
        plan_id = plan["plan_id"]
        assert plan_id.startswith("plan_")
        assert plan["validation"]["passed"] is True
        assert len(plan["days"]) == 3

        assert client.get(f"/api/plans/{plan_id}").status_code == 200
        assert client.get(f"/api/plans/by-profile/{profile_id}").status_code == 200

        # Test user-controlled stop swap using Day 1's first alternative if feasible
        day1 = plan["days"][0]
        old_attr = next(s for s in day1["stops"] if s["role"] == "attraction")
        if day1["alternatives"]:
            for alt in day1["alternatives"]:
                swap_res = client.post(
                    f"/api/plans/{plan_id}/swap",
                    json={
                        "day_number": 1,
                        "old_place_id": old_attr["place"]["place_id"],
                        "new_place_id": alt["place_id"],
                    },
                )
                if swap_res.status_code == 200:
                    swapped = swap_res.json()
                    assert swapped["validation"]["passed"] is True
                    break


def test_tight_budget_and_extreme_parser_inputs_never_return_500(tmp_path: Path) -> None:
    db_file = tmp_path / "tight_budget_regression.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200

        # Previously triggered HTTP 500 ValidationError inside route handler
        parse_res = client.post(
            "/api/profiles/parse",
            json={"city_id": "jaipur", "text": "solo backpacker 1 day Rs 5000000 total"},
        )
        assert parse_res.status_code == 200
        assert parse_res.json()["profile"]["daily_budget_inr"] <= 1_000_000

        # Previously raised uncaught ValueError -> HTTP 500 in plans router
        for city_id, payload in [
            (
                "pushkar",
                {
                    "city_id": "pushkar",
                    "duration_days": 14,
                    "group_type": "family",
                    "group_size": 4,
                    "budget_tier": "budget",
                    "daily_budget_inr": 500,
                    "diet": "jain",
                    "stay_tier": "hostel",
                    "mobility": "accessible",
                    "vibes": ["spiritual"],
                },
            ),
            (
                "jaipur",
                {
                    "city_id": "jaipur",
                    "duration_days": 14,
                    "group_type": "solo",
                    "group_size": 1,
                    "budget_tier": "budget",
                    "daily_budget_inr": 500,
                    "stay_tier": "hostel",
                    "vibes": ["heritage", "food"],
                },
            ),
        ]:
            gen_res = client.post(
                "/api/plans/generate",
                json={"city_id": city_id, "profile": payload, "use_osrm": False},
            )
            assert gen_res.status_code in (200, 400)
            if gen_res.status_code == 200:
                body = gen_res.json()
                assert body["days"]
                assert any("budget stretch" in n.lower() for n in body.get("quality_notes", []))
