"""Unit and API tests for Milestone 6 budget estimation and expense tracking."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.budget_config import load_budget_config
from app.config.settings import Settings
from app.main import create_app
from app.models.profile import BudgetTierPref, TravelGroupType, TripProfileInput, VibeTag


def _sample_profile() -> dict:
    return TripProfileInput(
        city_id="jaipur",
        traveler_name="Budget Test",
        duration_days=2,
        group_type=TravelGroupType.COUPLE,
        group_size=2,
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=9000,
        vibes=[VibeTag.HERITAGE, VibeTag.FOOD],
    ).model_dump(mode="json")


def test_budget_config_defaults() -> None:
    cfg = load_budget_config()
    assert cfg.default_buffer_pct == 0.10
    assert cfg.warn_threshold_pct == 0.85
    assert set(cfg.category_labels.keys()) == {"stay", "food", "transport", "entry", "buffer"}


def test_budget_estimate_expenses_variance_and_intercity_api(tmp_path: Path) -> None:
    db_file = tmp_path / "m6_budget.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        plan_res = client.post(
            "/api/plans/generate",
            json={
                "city_id": "jaipur",
                "profile": _sample_profile(),
                "use_osrm": False,
                "save": True,
            },
        )
        assert plan_res.status_code == 200
        plan = plan_res.json()
        plan_id = plan["plan_id"]

        # 1. Baseline 5-category pre-trip budget (stay, food, transport, entry, buffer)
        summary_res = client.get(f"/api/budget/{plan_id}")
        assert summary_res.status_code == 200
        summary = summary_res.json()
        assert summary["plan_id"] == plan_id
        assert summary["buffer_pct"] == 0.10
        assert summary["intercity_transport_inr"] == 0
        expected_local = sum(d["estimated_total_inr"] for d in plan["days"])
        assert summary["local_planned_inr"] == expected_local
        assert summary["buffer_planned_inr"] == round(expected_local * 0.10)
        assert summary["total_planned_inr"] == expected_local + summary["buffer_planned_inr"]
        assert summary["total_actual_inr"] == 0
        assert summary["remaining_inr"] == summary["total_planned_inr"]
        assert summary["overall_status"] == "on_track"
        assert [c["category"] for c in summary["categories"]] == [
            "stay",
            "food",
            "transport",
            "entry",
            "buffer",
        ]

        # 2. Attach M5 intercity transport selection (Delhi express train round-trip)
        with_intercity = client.get(
            f"/api/budget/{plan_id}?origin_id=delhi&transport_option_id=del-train-express&buffer_pct=0.15"
        )
        assert with_intercity.status_code == 200
        ic_body = with_intercity.json()
        assert ic_body["intercity_transport_inr"] > 0
        assert ic_body["intercity_selection"]["option_id"] == "del-train-express"
        expected_core = expected_local + ic_body["intercity_transport_inr"]
        assert ic_body["buffer_planned_inr"] == round(expected_core * 0.15)

        # 3. Record actual expenses across food and entry -> check planned-vs-actual variance & alerts
        food_planned = next(c["planned_inr"] for c in summary["categories"] if c["category"] == "food")
        exp1_res = client.post(
            "/api/budget/expenses",
            json={
                "plan_id": plan_id,
                "day_number": 1,
                "category": "food",
                "title": "Dinner at LMB Johari Bazaar",
                "amount_inr": food_planned + 450,
                "note": "Thali + kachori",
            },
        )
        assert exp1_res.status_code == 201
        exp1 = exp1_res.json()

        exp2_res = client.post(
            "/api/budget/expenses",
            json={
                "plan_id": plan_id,
                "day_number": 2,
                "category": "buffer",
                "title": "Emergency umbrella & mineral water",
                "amount_inr": 250,
            },
        )
        assert exp2_res.status_code == 201

        after_res = client.get(f"/api/budget/{plan_id}")
        assert after_res.status_code == 200
        after = after_res.json()
        food_cat = next(c for c in after["categories"] if c["category"] == "food")
        assert food_cat["actual_inr"] == food_planned + 450
        assert food_cat["variance_inr"] == 450
        assert food_cat["status"] == "over_budget"
        assert after["total_actual_inr"] == food_planned + 700
        assert after["days"][0]["actual_inr"] == food_planned + 450
        assert after["days"][1]["actual_inr"] == 250
        assert any("over planned estimate" in alert.lower() for alert in after["alerts"])

        # 4. Delete expense -> totals update cleanly
        del_res = client.delete(f"/api/budget/expenses/{exp1['expense_id']}")
        assert del_res.status_code == 200
        reverted = client.get(f"/api/budget/{plan_id}").json()
        assert reverted["total_actual_inr"] == 250

        # 5. Error handling: missing plan/expense and out-of-range day
        assert client.get("/api/budget/plan_missing").status_code == 404
        assert client.delete("/api/budget/expenses/exp_missing").status_code == 404
        assert (
            client.post(
                "/api/budget/expenses",
                json={
                    "plan_id": plan_id,
                    "day_number": 9,
                    "category": "food",
                    "title": "Late dinner",
                    "amount_inr": 300,
                },
            ).status_code
            == 400
        )
