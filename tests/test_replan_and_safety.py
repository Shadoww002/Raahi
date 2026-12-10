"""Unit and API tests for Milestone 7 dynamic replanning and curated safety panel."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.settings import Settings
from app.main import create_app
from app.models.place import IndoorOutdoor
from app.models.plan import ReplanReason, ReplanRequest, StopRole
from app.models.profile import BudgetTierPref, TravelGroupType, TripPace, TripProfileInput, VibeTag
from app.planner.engine import generate_itinerary
from app.planner.replanner import replan_day_in_plan
from app.services.place_loader import load_places
from app.services.safety_service import load_city_safety


def _sample_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        traveler_name="M7 Tester",
        duration_days=2,
        group_type=TravelGroupType.COUPLE,
        group_size=2,
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=10000,
        pace=TripPace.MODERATE,
        vibes=[VibeTag.HERITAGE, VibeTag.PHOTOGRAPHY],
    )


def test_curated_safety_provenance_and_zones() -> None:
    city_cfg = load_city_config("jaipur")
    safety = load_city_safety(city_cfg)
    assert safety.city_id == "jaipur"
    assert len(safety.emergency_numbers) >= 4
    assert len(safety.area_cautions) >= 4
    assert len(safety.scam_warnings) >= 3

    for item in safety.emergency_numbers:
        assert item.verified is False
        assert item.source == "curated:raahi"
        assert item.number.isdigit()
    for caution in safety.area_cautions:
        assert caution.verified is False
        assert caution.severity in {"low", "moderate", "high"}
    for scam in safety.scam_warnings:
        assert scam.verified is False
        assert scam.how_to_avoid


def test_replan_closed_rain_and_late_deterministic_unit() -> None:
    city_cfg = load_city_config("jaipur")
    places = load_places("jaipur")
    plan = generate_itinerary(
        places=places,
        profile=_sample_profile(),
        city_cfg=city_cfg,
        use_osrm=False,
    )
    assert plan.validation.passed

    day1 = plan.days[0]
    first_attr = next(s for s in day1.stops if s.role == StopRole.ATTRACTION)

    # 1. Closed attraction replacement
    closed_res = replan_day_in_plan(
        plan=plan,
        req=ReplanRequest(
            day_number=1,
            reason=ReplanReason.CLOSED,
            closed_place_id=first_attr.place.place_id,
        ),
        all_places=places,
        city_cfg=city_cfg,
    )
    assert closed_res.plan.validation.passed
    assert first_attr.place.name in closed_res.dropped_place_names
    new_day1_ids = {s.place.place_id for s in closed_res.plan.days[0].stops}
    assert first_attr.place.place_id not in new_day1_ids

    # 2. Rainy day outdoor -> sheltered replacement
    rain_res = replan_day_in_plan(
        plan=plan,
        req=ReplanRequest(day_number=1, reason=ReplanReason.RAIN),
        all_places=places,
        city_cfg=city_cfg,
    )
    assert rain_res.plan.validation.passed
    assert rain_res.changes_made
    # Any newly added places must be indoor or mixed (not outdoor)
    if rain_res.added_place_names:
        added_stops = [
            s
            for s in rain_res.plan.days[0].stops
            if s.place.name in rain_res.added_place_names
        ]
        assert all(
            s.place.indoor_outdoor in {IndoorOutdoor.INDOOR, IndoorOutdoor.MIXED}
            for s in added_stops
        )

    # 3. Running late (+120 min) shifts day_start and keeps constraints valid
    orig_start = day1.stops[0].departure_min
    late_res = replan_day_in_plan(
        plan=plan,
        req=ReplanRequest(day_number=1, reason=ReplanReason.LATE, delay_minutes=120),
        all_places=places,
        city_cfg=city_cfg,
    )
    assert late_res.plan.validation.passed
    assert late_res.plan.days[0].stops[0].departure_min == orig_start + 120
    assert "Shifted Day 1" in late_res.changes_made[0]


def test_replan_and_safety_api_roundtrips(tmp_path: Path) -> None:
    db_file = tmp_path / "m7_replan.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        safety_res = client.get("/api/safety?city_id=jaipur")
        assert safety_res.status_code == 200
        assert len(safety_res.json()["emergency_numbers"]) >= 4
        assert client.get("/api/safety?city_id=nowhere").status_code == 404

        gen = client.post(
            "/api/plans/generate",
            json={
                "city_id": "jaipur",
                "profile": _sample_profile().model_dump(mode="json"),
                "save": True,
            },
        )
        assert gen.status_code == 200
        plan = gen.json()
        plan_id = plan["plan_id"]
        target_stop = next(
            s for s in plan["days"][0]["stops"] if s["role"] == "attraction"
        )

        # Closed stop via API persists to SQLite
        replan_closed = client.post(
            f"/api/plans/{plan_id}/replan",
            json={
                "day_number": 1,
                "reason": "closed",
                "closed_place_id": target_stop["place"]["place_id"],
            },
        )
        assert replan_closed.status_code == 200
        body = replan_closed.json()
        assert body["reason"] == "closed"
        assert body["plan"]["validation"]["passed"] is True

        # Fetch saved plan and confirm change persisted
        fetched = client.get(f"/api/plans/{plan_id}")
        assert fetched.status_code == 200
        fetched_ids = {s["place"]["place_id"] for s in fetched.json()["days"][0]["stops"]}
        assert target_stop["place"]["place_id"] not in fetched_ids

        # Late shift via API
        replan_late = client.post(
            f"/api/plans/{plan_id}/replan",
            json={"day_number": 2, "reason": "late", "delay_minutes": 90},
        )
        assert replan_late.status_code == 200
        assert replan_late.json()["plan"]["validation"]["passed"] is True

        # Error cases
        assert (
            client.post(
                f"/api/plans/{plan_id}/replan",
                json={"day_number": 8, "reason": "rain"},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/plans/plan_missing/replan",
                json={"day_number": 1, "reason": "rain"},
            ).status_code
            == 404
        )
