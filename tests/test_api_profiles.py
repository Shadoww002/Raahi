"""Integration tests for FastAPI app shell, SQLite persistence, and profile APIs."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.main import create_app


def _make_test_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "test_raahi.db"
    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        llm_api_key="",
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_health_cities_and_places_preview(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert root.json()["status"] == "ok"

        health = client.get(
            "/api/health",
            headers={"Origin": "https://raahi-demo.vercel.app"},
        )
        assert health.status_code == 200
        assert (
            health.headers.get("access-control-allow-origin")
            == "https://raahi-demo.vercel.app"
        )
        body = health.json()
        assert body["status"] == "ok"
        assert body["app"] == "Raahi"
        assert body["places_loaded"] >= 150
        assert body["llm_configured"] is False

        cities = client.get("/api/cities")
        assert cities.status_code == 200
        jaipur = next(c for c in cities.json() if c["city_id"] == "jaipur")
        assert jaipur["stats"]["total"] >= 150

        preview = client.get("/api/places/preview?city_id=jaipur&category=attraction&limit=4")
        assert preview.status_code == 200
        places = preview.json()
        assert len(places) == 4
        assert all(p["category"] == "attraction" for p in places)


def test_parse_save_fetch_and_update_profile_roundtrip(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        assert client.post("/api/auth/guest", json={"name": "Sanjay"}).status_code == 200
        # 1. Parse natural language
        parse_res = client.post(
            "/api/profiles/parse",
            json={
                "city_id": "jaipur",
                "text": "3 days with parents, forts and street food, relaxed pace, ₹18,000",
            },
        )
        assert parse_res.status_code == 200
        parsed = parse_res.json()
        assert parsed["parser_mode"] == "rule_based"
        assert parsed["profile"]["duration_days"] == 3
        assert parsed["profile"]["group_type"] == "family"
        assert parsed["profile"]["has_seniors"] is True

        # 2. Customize & save via API
        payload = parsed["profile"]
        payload["traveler_name"] = "Sanjay"
        save_res = client.post("/api/profiles", json=payload)
        assert save_res.status_code == 201
        saved = save_res.json()
        profile_id = saved["profile_id"]
        assert profile_id.startswith("prof_")
        assert saved["traveler_name"] == "Sanjay"

        # 3. Fetch saved profile & list profiles
        get_res = client.get(f"/api/profiles/{profile_id}")
        assert get_res.status_code == 200
        assert get_res.json()["profile_id"] == profile_id

        list_res = client.get("/api/profiles")
        assert list_res.status_code == 200
        assert any(p["profile_id"] == profile_id for p in list_res.json())

        # 4. Update saved profile
        payload["duration_days"] = 4
        payload["pace"] = "moderate"
        put_res = client.put(f"/api/profiles/{profile_id}", json=payload)
        assert put_res.status_code == 200
        assert put_res.json()["duration_days"] == 4
        assert put_res.json()["pace"] == "moderate"


def test_invalid_city_or_profile_returns_404_or_422(tmp_path: Path) -> None:
    with _make_test_client(tmp_path) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        assert client.get("/api/profiles/prof_missing").status_code == 404
        assert (
            client.post("/api/profiles/parse", json={"city_id": "atlantis", "text": "3 days"}).status_code
            == 404
        )
        assert (
            client.post("/api/profiles", json={"city_id": "jaipur", "duration_days": 99}).status_code
            == 422
        )


def test_rajasthan_cities_catalog_transport_and_safety(tmp_path: Path) -> None:
    expected_cities = ["jaipur", "udaipur", "jodhpur", "jaisalmer", "pushkar"]
    with _make_test_client(tmp_path) as client:
        cities_res = client.get("/api/cities")
        assert cities_res.status_code == 200
        cities = cities_res.json()
        city_ids = [c["city_id"] for c in cities]
        assert city_ids[:5] == expected_cities
        for city in cities:
            assert city["tagline"]
            assert city["stats"]["total"] >= 75

        for cid in ("udaipur", "jodhpur", "jaisalmer", "pushkar"):
            tr_res = client.get(f"/api/transport?city_id={cid}&origin=delhi")
            assert tr_res.status_code == 200
            assert len(tr_res.json()["results"]) >= 2

            sf_res = client.get(f"/api/safety?city_id={cid}")
            assert sf_res.status_code == 200
            assert len(sf_res.json()["emergency_numbers"]) >= 3
            assert len(sf_res.json()["scam_warnings"]) >= 2


def test_google_auth_config_verification_and_email_profile_filtering(tmp_path: Path) -> None:
    db_file = tmp_path / "test_google_auth.db"
    # 1. Default unconfigured auth -> enabled=False
    with _make_test_client(tmp_path) as client:
        cfg_res = client.get("/api/auth/config")
        assert cfg_res.status_code == 200
        assert cfg_res.json() == {"enabled": False, "client_id": ""}

    # 2. Configured Google Client ID -> enabled=True, tokeninfo verified + filtered profiles
    settings = Settings(
        database_url=f"sqlite:///{db_file.as_posix()}",
        llm_api_key="",
        google_client_id="test-client-id.apps.googleusercontent.com",
    )
    with TestClient(create_app(settings=settings)) as client:
        cfg_res = client.get("/api/auth/config")
        assert cfg_res.status_code == 200
        assert cfg_res.json() == {
            "enabled": True,
            "client_id": "test-client-id.apps.googleusercontent.com",
        }

        mock_ok = MagicMock()
        mock_ok.status_code = 200
        mock_ok.json.return_value = {
            "aud": "test-client-id.apps.googleusercontent.com",
            "sub": "google-sub-123",
            "email": "sanjay@example.com",
            "email_verified": "true",
            "name": "Sanjay Travel",
            "picture": "https://example.com/avatar.png",
        }
        with patch("app.services.auth_service.httpx.get", return_value=mock_ok):
            auth_res = client.post(
                "/api/auth/google",
                json={"credential": "dummy.jwt.token.value"},
            )
            assert auth_res.status_code == 200
            body = auth_res.json()
            assert body["token"]
            assert body["user"]["email"] == "sanjay@example.com"
            assert body["user"]["name"] == "Sanjay Travel"
            assert body["user"]["auth_provider"] == "google"

        mock_bad_aud = MagicMock()
        mock_bad_aud.status_code = 200
        mock_bad_aud.json.return_value = {
            "aud": "wrong-client-id.apps.googleusercontent.com",
            "email": "sanjay@example.com",
            "email_verified": "true",
        }
        with patch("app.services.auth_service.httpx.get", return_value=mock_bad_aud):
            bad_res = client.post(
                "/api/auth/google",
                json={"credential": "dummy.jwt.token.value"},
            )
            assert bad_res.status_code == 401

        # Create profiles bound to authenticated Google caller + separate guest caller
        p1 = client.post(
            "/api/profiles",
            json={
                "city_id": "jaipur",
                "traveler_name": "Sanjay Travel",
                "traveler_email": "sanjay@example.com",
            },
        )
        assert p1.status_code == 201
        listed_a = client.get("/api/profiles")
        assert listed_a.status_code == 200
        assert len(listed_a.json()) == 1
        assert listed_a.json()[0]["profile_id"] == p1.json()["profile_id"]

        # Change city inside saved profile via PUT
        updated_payload = p1.json()
        updated_payload["city_id"] = "jodhpur"
        put_res = client.put(f"/api/profiles/{p1.json()['profile_id']}", json=updated_payload)
        assert put_res.status_code == 200
        assert put_res.json()["city_id"] == "jodhpur"

        # Separate guest client cannot see Sanjay's profile
        with TestClient(client.app) as client_b:
            assert client_b.post("/api/auth/guest", json={"name": "Other User"}).status_code == 200
            p2 = client_b.post(
                "/api/profiles",
                json={
                    "city_id": "udaipur",
                    "traveler_name": "Other User",
                },
            )
            assert p2.status_code == 201
            listed_b = client_b.get("/api/profiles")
            assert listed_b.status_code == 200
            assert len(listed_b.json()) == 1
            assert listed_b.json()[0]["profile_id"] == p2.json()["profile_id"]
