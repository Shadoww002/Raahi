"""Tests for multi-city Rajasthan circuit generation, intercity legs & budget synthesis."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.main import create_app


def test_multi_city_rajasthan_circuit_api(tmp_path: Path) -> None:
    db_file = tmp_path / "circuit.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={"name": "Circuit Traveller"}).status_code == 200

        res = client.post(
            "/api/plans/circuit",
            json={
                "city_ids": ["jaipur", "jodhpur", "jaisalmer"],
                "total_days": 6,
                "profile": {
                    "city_id": "jaipur",
                    "duration_days": 6,
                    "start_date": "2026-12-15",
                    "end_date": "2026-12-20",
                    "group_type": "couple",
                    "group_size": 2,
                    "daily_budget_inr": 8000,
                    "vibes": ["heritage", "food"],
                },
                "save_legs": True,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["total_days"] == 6
        assert body["city_ids"] == ["jaipur", "jodhpur", "jaisalmer"]
        assert len(body["city_plans"]) == 3
        assert len(body["intercity_legs"]) == 2
        assert body["all_validations_passed"] is True

        # Check dates progress continuously across city base stays
        assert body["city_plans"][0]["days"][0]["date_iso"] == "2026-12-15"
        assert body["city_plans"][1]["days"][0]["date_iso"] == "2026-12-17"
        assert body["city_plans"][2]["days"][0]["date_iso"] == "2026-12-19"

        # Check combined budget accounting
        assert body["total_estimated_cost_inr"] == (
            body["total_local_cost_inr"] + body["total_intercity_cost_inr"]
        )
        assert body["intercity_legs"][0]["from_city_id"] == "jaipur"
        assert body["intercity_legs"][0]["to_city_id"] == "jodhpur"
        assert body["intercity_legs"][1]["from_city_id"] == "jodhpur"
        assert body["intercity_legs"][1]["to_city_id"] == "jaisalmer"

        # Distance-fallback route (udaipur -> jodhpur or pushkar -> udaipur) works cleanly too
        res2 = client.post(
            "/api/plans/circuit",
            json={
                "city_ids": ["jaipur", "pushkar", "udaipur"],
                "total_days": 5,
                "days_per_city": [2, 1, 2],
            },
        )
        assert res2.status_code == 200
        b2 = res2.json()
        assert b2["total_days"] == 5
        assert len(b2["city_plans"][1]["days"]) == 1
        assert b2["all_validations_passed"] is True
        assert all(leg["cost_is_estimate"] is True for leg in b2["intercity_legs"])

        # Bad circuit inputs return 400
        bad_city = client.post(
            "/api/plans/circuit",
            json={"city_ids": ["jaipur", "jaipur"], "total_days": 4},
        )
        assert bad_city.status_code == 400
