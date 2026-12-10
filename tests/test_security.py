"""Security, authentication, ownership isolation, sharing, rate limit & migration tests."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from app.config.settings import Settings
from app.main import create_app
from app.models.migrations import run_migrations
from app.models.plan import StopRole


def _make_settings(tmp_path: Path, name: str = "sec.db", **overrides: object) -> Settings:
    db_file = tmp_path / name
    return Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        llm_api_key="",
        session_secret="test-secret-for-raahi-security-suite-only",
        **overrides,
    )


def test_unauthenticated_access_rejected_across_protected_endpoints(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path, "unauth.db"))
    with TestClient(app) as anon:
        assert anon.get("/api/auth/me").status_code == 401
        assert anon.get("/api/profiles").status_code == 401
        assert anon.post("/api/profiles", json={"city_id": "jaipur"}).status_code == 401
        assert anon.get("/api/profiles/prof_missing").status_code == 401
        assert anon.put("/api/profiles/prof_missing", json={"city_id": "jaipur"}).status_code == 401
        assert anon.delete("/api/profiles/prof_missing").status_code == 401

        assert anon.get("/api/plans").status_code == 401
        assert (
            anon.post("/api/plans/generate", json={"city_id": "jaipur", "save": True}).status_code
            == 401
        )
        assert (
            anon.post(
                "/api/plans/generate",
                json={"city_id": "jaipur", "profile_id": "prof_1", "save": False},
            ).status_code
            == 401
        )
        assert anon.get("/api/plans/plan_1").status_code == 401
        assert anon.get("/api/plans/by-profile/prof_1").status_code == 401
        assert anon.get("/api/plans/plan_1/map-data").status_code == 401
        assert (
            anon.post(
                "/api/plans/plan_1/swap",
                json={"day_number": 1, "old_place_id": "a", "new_place_id": "b"},
            ).status_code
            == 401
        )
        assert (
            anon.post("/api/plans/plan_1/replan", json={"day_number": 1, "reason": "rain"}).status_code
            == 401
        )
        assert anon.post("/api/plans/plan_1/undo").status_code == 401
        assert anon.post("/api/plans/plan_1/share").status_code == 401

        assert anon.get("/api/budget/plan_1").status_code == 401
        assert (
            anon.post(
                "/api/budget/expenses",
                json={
                    "plan_id": "plan_1",
                    "day_number": 1,
                    "category": "food",
                    "title": "Tea",
                    "amount_inr": 50,
                },
            ).status_code
            == 401
        )
        assert anon.delete("/api/budget/expenses/exp_1").status_code == 401
        assert anon.post("/api/demo/bootstrap?city_id=jaipur").status_code == 401


def test_cross_user_isolation_and_read_only_sharing(tmp_path: Path) -> None:
    app = create_app(settings=_make_settings(tmp_path, "isolation.db"))
    with TestClient(app) as client_a, TestClient(app) as client_b, TestClient(app) as client_anon:
        sess_a = client_a.post("/api/auth/guest", json={"name": "Aarav", "origin_city": "Delhi"})
        sess_b = client_b.post("/api/auth/guest", json={"name": "Bhavna", "origin_city": "Mumbai"})
        assert sess_a.status_code == 200 and sess_b.status_code == 200

        token_a = sess_a.json()["token"]
        me_a = client_a.get("/api/auth/me")
        assert me_a.status_code == 200
        assert me_a.json()["name"] == "Aarav"

        # User A creates profile, plan, and expense
        prof_a_res = client_a.post(
            "/api/profiles",
            json={
                "city_id": "jaipur",
                "traveler_name": "Aarav Secret",
                "traveler_email": "aarav@example.com",
                "source_text": "Private wedding notes with partner",
                "duration_days": 2,
            },
        )
        assert prof_a_res.status_code == 201
        profile_a = prof_a_res.json()["profile_id"]

        plan_a_res = client_a.post(
            "/api/plans/generate",
            json={
                "city_id": "jaipur",
                "profile_id": profile_a,
                "use_osrm": False,
                "save": True,
            },
        )
        assert plan_a_res.status_code == 200
        plan_a = plan_a_res.json()
        plan_a_id = plan_a["plan_id"]
        day1_attr = next(s for s in plan_a["days"][0]["stops"] if s["role"] == StopRole.ATTRACTION.value)

        exp_a_res = client_a.post(
            "/api/budget/expenses",
            json={
                "plan_id": plan_a_id,
                "day_number": 1,
                "category": "food",
                "title": "Kachori & chai",
                "amount_inr": 180,
            },
        )
        assert exp_a_res.status_code == 201
        exp_a_id = exp_a_res.json()["expense_id"]

        # User B list endpoints are isolated and never include User A's records
        assert client_b.get("/api/profiles").json() == []
        assert client_b.get("/api/plans").json() == []

        # User B gets 403 across EVERY User A resource
        assert client_b.get(f"/api/profiles/{profile_a}").status_code == 403
        assert (
            client_b.put(f"/api/profiles/{profile_a}", json={"city_id": "udaipur"}).status_code
            == 403
        )
        assert client_b.delete(f"/api/profiles/{profile_a}").status_code == 403
        assert client_b.get(f"/api/recommendations?city_id=jaipur&profile_id={profile_a}").status_code == 403
        assert (
            client_b.post("/api/recommendations", json={"city_id": "jaipur", "profile_id": profile_a}).status_code
            == 403
        )
        assert (
            client_b.get(f"/api/transport?city_id=jaipur&origin_id=delhi&profile_id={profile_a}").status_code
            == 403
        )
        assert (
            client_b.post(
                "/api/plans/generate",
                json={"city_id": "jaipur", "profile_id": profile_a, "save": False},
            ).status_code
            == 403
        )

        assert client_b.get(f"/api/plans/{plan_a_id}").status_code == 403
        assert client_b.get(f"/api/plans/by-profile/{profile_a}").status_code == 403
        assert client_b.get(f"/api/plans/{plan_a_id}/map-data").status_code == 403
        assert (
            client_b.post(
                f"/api/plans/{plan_a_id}/swap",
                json={
                    "day_number": 1,
                    "old_place_id": day1_attr["place"]["place_id"],
                    "new_place_id": day1_attr["place"]["place_id"],
                },
            ).status_code
            == 403
        )
        assert (
            client_b.post(
                f"/api/plans/{plan_a_id}/replan",
                json={"day_number": 1, "reason": "rain"},
            ).status_code
            == 403
        )
        assert client_b.post(f"/api/plans/{plan_a_id}/undo").status_code == 403
        assert client_b.post(f"/api/plans/{plan_a_id}/share").status_code == 403
        assert client_b.get(f"/api/budget/{plan_a_id}").status_code == 403
        assert (
            client_b.post(
                "/api/budget/expenses",
                json={
                    "plan_id": plan_a_id,
                    "day_number": 1,
                    "category": "entry",
                    "title": "Hijacked entry",
                    "amount_inr": 500,
                },
            ).status_code
            == 403
        )
        assert client_b.delete(f"/api/budget/expenses/{exp_a_id}").status_code == 403

        # User A creates read-only share link; anonymous viewer reads sanitized plan
        share_res = client_a.post(f"/api/plans/{plan_a_id}/share")
        assert share_res.status_code == 200
        share_token = share_res.json()["share_token"]
        assert share_res.json()["read_only"] is True
        assert share_token.startswith("shr_")

        shared_view = client_anon.get(f"/api/plans/shared/{share_token}")
        assert shared_view.status_code == 200
        shared_body = shared_view.json()
        assert shared_body["is_read_only"] is True
        assert shared_body["profile_id"] is None
        assert shared_body["profile_used"]["traveler_name"] == "Shared Traveller"
        assert shared_body["profile_used"]["traveler_email"] == ""
        assert shared_body["profile_used"]["source_text"] == ""
        assert len(shared_body["days"]) == 2
        assert client_anon.get("/api/plans/shared/shr_does_not_exist").status_code == 404

        # Undo after User A replans
        replan_res = client_a.post(
            f"/api/plans/{plan_a_id}/replan",
            json={"day_number": 1, "reason": "rain"},
        )
        assert replan_res.status_code == 200
        assert replan_res.json()["plan"]["can_undo"] is True

        undo_res = client_a.post(f"/api/plans/{plan_a_id}/undo")
        assert undo_res.status_code == 200
        assert undo_res.json()["plan_id"] == plan_a_id
        assert undo_res.json()["version"] >= 3

        # Bearer token works even from an anonymous header-only client
        bearer_res = client_anon.get(
            f"/api/profiles/{profile_a}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert bearer_res.status_code == 200

        # User A deletes own profile cleanly & logs out
        assert client_a.delete(f"/api/profiles/{profile_a}").status_code == 200
        assert client_a.get(f"/api/profiles/{profile_a}").status_code == 404
        assert client_a.post("/api/auth/logout").status_code == 200
        assert client_a.get("/api/auth/me").status_code == 401


def test_rate_limiting_and_demo_disabled_gate(tmp_path: Path) -> None:
    app = create_app(
        settings=_make_settings(
            tmp_path,
            "ratelimit.db",
            rate_limit_auth_rpm=2,
            enable_demo_mode=False,
        )
    )
    with TestClient(app) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        assert client.post("/api/auth/guest", json={}).status_code == 200
        third = client.post("/api/auth/guest", json={})
        assert third.status_code == 429
        assert "Retry-After" in third.headers

        demo_blocked = client.post("/api/demo/bootstrap?city_id=jaipur")
        assert demo_blocked.status_code == 403


def test_legacy_pre_ownership_sqlite_migration_preserves_rows(tmp_path: Path) -> None:
    legacy_db = tmp_path / "legacy.db"
    conn = sqlite3.connect(legacy_db)
    conn.executescript(
        """
        CREATE TABLE trip_profiles (
            profile_id VARCHAR(64) PRIMARY KEY,
            city_id VARCHAR(64) NOT NULL,
            traveler_name VARCHAR(120) NOT NULL,
            traveler_email VARCHAR(160) NOT NULL,
            duration_days INTEGER NOT NULL,
            daily_budget_inr INTEGER NOT NULL,
            profile_json TEXT NOT NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        );
        CREATE TABLE trip_plans (
            plan_id VARCHAR(64) PRIMARY KEY,
            profile_id VARCHAR(64),
            city_id VARCHAR(64) NOT NULL,
            duration_days INTEGER NOT NULL,
            total_estimated_cost_inr INTEGER NOT NULL,
            plan_json TEXT NOT NULL,
            created_at DATETIME NOT NULL
        );
        CREATE TABLE trip_expenses (
            expense_id VARCHAR(64) PRIMARY KEY,
            plan_id VARCHAR(64) NOT NULL,
            day_number INTEGER NOT NULL,
            category VARCHAR(32) NOT NULL,
            title VARCHAR(200) NOT NULL,
            amount_inr INTEGER NOT NULL,
            note VARCHAR(400) NOT NULL,
            created_at DATETIME NOT NULL
        );
        INSERT INTO trip_profiles VALUES (
            'prof_legacy', 'jaipur', 'Legacy User', '', 2, 5000, '{}', '2026-01-01T00:00:00', '2026-01-01T00:00:00'
        );
        """
    )
    conn.commit()
    conn.close()

    engine = create_engine(f"sqlite:///{legacy_db.as_posix()}")
    applied = run_migrations(engine)
    assert "0001_base_tables" in applied
    assert "0002_ownership_and_revisions" in applied
    assert "0003_plan_stops_and_accounts" in applied

    inspector = inspect(engine)
    assert {"schema_migrations", "user_accounts", "plan_stops"}.issubset(
        set(inspector.get_table_names())
    )
    plan_cols = {c["name"] for c in inspector.get_columns("trip_plans")}
    assert {"owner_id", "share_token", "version", "is_demo", "history_json"}.issubset(plan_cols)

    with engine.connect() as db_conn:
        row = db_conn.execute(
            text("SELECT profile_id, owner_id FROM trip_profiles WHERE profile_id='prof_legacy'")
        ).first()
        assert row is not None
        assert row[0] == "prof_legacy"
        assert row[1] == "legacy_unassigned"
