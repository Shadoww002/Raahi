"""Integration test for Milestone 8 pre-loaded Demo Mode bootstrap."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.main import create_app


def test_demo_bootstrap_creates_profile_plan_and_expenses(tmp_path: Path) -> None:
    db_file = tmp_path / "m8_demo.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        res = client.post("/api/demo/bootstrap?city_id=jaipur")
        assert res.status_code == 200
        body = res.json()
        assert body["demo_mode"] is True
        assert body["city_id"] == "jaipur"
        assert body["profile"]["profile_id"].startswith("prof_")
        assert body["plan"]["plan_id"].startswith("plan_")
        assert body["plan"]["demo_mode"] is True
        assert body["plan"]["validation"]["passed"] is True
        assert len(body["plan"]["days"]) == 3
        assert body["expenses_seeded"] == 3
        assert "plan_" not in body["message"]
        assert "verified schedule" not in body["message"].lower()

        plan_id = body["plan"]["plan_id"]
        budget_res = client.get(f"/api/budget/{plan_id}")
        assert budget_res.status_code == 200
        budget = budget_res.json()
        assert len(budget["expenses"]) == 3
        assert budget["total_actual_inr"] > 0

        assert client.post("/api/demo/bootstrap?city_id=unknown").status_code == 404


def test_demo_bootstrap_supports_additional_rajasthan_cities(tmp_path: Path) -> None:
    db_file = tmp_path / "m8_demo_multi.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        for cid in ("udaipur", "jodhpur", "jaisalmer", "pushkar"):
            res = client.post(f"/api/demo/bootstrap?city_id={cid}")
            assert res.status_code == 200
            body = res.json()
            assert body["city_id"] == cid
            assert body["profile"]["city_id"] == cid
            assert body["plan"]["city_id"] == cid
            assert body["plan"]["validation"]["passed"] is True
            assert len(body["plan"]["days"]) == 3
