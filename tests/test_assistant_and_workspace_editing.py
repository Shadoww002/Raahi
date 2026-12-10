"""Comprehensive backend tests for In-Trip Assistant, Saved Places, and V2 Itinerary Editing."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.settings import Settings
from app.llm.travel_assistant import answer_travel_query
from app.main import create_app
from app.models.assistant import AssistantQueryRequest
from app.models.plan import StopRole, TripPlan
from app.services.place_loader import load_places
from app.services.safety_service import load_city_safety


def _bootstrap_plan(client: TestClient) -> tuple[str, dict]:
    assert client.post("/api/auth/guest", json={"name": "Traveler A"}).status_code == 200
    gen = client.post(
        "/api/plans/generate",
        json={
            "city_id": "jaipur",
            "profile": {
                "city_id": "jaipur",
                "duration_days": 3,
                "daily_budget_inr": 8000,
                "vibes": ["heritage", "food", "art_culture"],
                "diet": "veg",
                "pace": "moderate",
                "start_date": "2026-12-15",
                "end_date": "2026-12-17",
            },
            "save": True,
        },
    )
    assert gen.status_code == 200, gen.text
    plan = gen.json()
    return plan["plan_id"], plan


def test_saved_places_crud_and_owner_isolation(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{(tmp_path / 'sav.db').as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client_a, TestClient(create_app(settings=settings)) as client_b:
        assert client_a.get("/api/saved-places").status_code == 401
        assert client_a.post("/api/auth/guest", json={"name": "User A"}).status_code == 200
        assert client_b.post("/api/auth/guest", json={"name": "User B"}).status_code == 200

        preview = client_a.get("/api/places/preview?city_id=jaipur&limit=1").json()
        pid = preview[0]["place_id"]

        saved = client_a.post("/api/saved-places", json={"place_id": pid, "city_id": "jaipur", "note": "Sunset visit"})
        assert saved.status_code == 200
        assert saved.json()["place"]["place_id"] == pid

        list_a = client_a.get("/api/saved-places?city_id=jaipur").json()
        assert len(list_a) == 1
        assert list_a[0]["note"] == "Sunset visit"

        # User B does not see or delete User A's bookmarks
        assert client_b.get("/api/saved-places").json() == []
        assert client_b.delete(f"/api/saved-places/{pid}").status_code == 404

        assert client_a.delete(f"/api/saved-places/{pid}").status_code == 200
        assert client_a.get("/api/saved-places").json() == []


def test_assistant_context_budget_weather_nearby_and_security(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'asst.db').as_posix()}",
        llm_api_key="invalid-unreachable-key",
        llm_base_url="http://127.0.0.1:1/v1",
    )
    with TestClient(create_app(settings=settings)) as client_a, TestClient(create_app(settings=settings)) as client_b:
        # 1. Requires authentication
        unauth = client_a.post("/api/assistant/query", json={"city_id": "jaipur", "message": "Two hours free"})
        assert unauth.status_code == 401

        plan_id, plan = _bootstrap_plan(client_a)
        assert client_b.post("/api/auth/guest", json={"name": "Intruder B"}).status_code == 200

        # 2. Cross-user authorization check
        intrude = client_b.post(
            "/api/assistant/query",
            json={"plan_id": plan_id, "city_id": "jaipur", "message": "How much budget is remaining?"},
        )
        assert intrude.status_code == 403

        # 3. Record live expense, verify budget Q&A reflects real remaining budget & spent today
        exp = client_a.post(
            "/api/budget/expenses",
            json={"plan_id": plan_id, "day_number": 1, "category": "food", "title": "Thali", "amount_inr": 650},
        )
        assert exp.status_code == 201
        b_rem = client_a.post(
            "/api/assistant/query",
            json={"plan_id": plan_id, "city_id": "jaipur", "day_number": 1, "message": "How much of my budget is remaining?"},
        )
        assert b_rem.status_code == 200
        assert "₹650" in b_rem.json()["answer"]
        assert b_rem.json()["used_llm"] is False  # LLM failure fell back deterministically cleanly!

        # 4. Free-time nearby picks exclude already-planned itinerary attractions
        scheduled_ids = {
            s["place"]["place_id"]
            for d in plan["days"]
            for s in d["stops"]
            if s["role"] not in {"stay_start", "stay_end"}
        }
        nearby = client_a.post(
            "/api/assistant/query",
            json={"plan_id": plan_id, "city_id": "jaipur", "day_number": 1, "message": "I have two hours free. What can I visit?"},
        )
        assert nearby.status_code == 200
        suggestions = nearby.json()["suggested_places"]
        assert suggestions
        assert all(sp["place"]["place_id"] not in scheduled_ids for sp in suggestions)

        # 5. Weather honest missing-feed fallback + confirmable replan action
        rain = client_a.post(
            "/api/assistant/query",
            json={"plan_id": plan_id, "city_id": "jaipur", "day_number": 1, "message": "It is raining. Suggest indoor activities."},
        )
        assert rain.status_code == 200
        assert "live_weather_feed" in rain.json()["missing_context"]
        assert any(act["action_type"] == "replan" and act["requires_confirmation"] is True for act in rain.json()["proposed_actions"])

        # 6. Pending & directions check
        pending = client_a.post(
            "/api/assistant/query",
            json={"plan_id": plan_id, "city_id": "jaipur", "day_number": 1, "message": "Which attractions are still pending?"},
        )
        assert pending.status_code == 200
        assert "pending" in pending.json()["answer"].lower()


def test_assistant_missing_plan_context_fallback() -> None:
    places = load_places("udaipur")
    cfg = load_city_config("udaipur")
    safety = load_city_safety(cfg)
    res = answer_travel_query(
        req=AssistantQueryRequest(city_id="udaipur", message="How much budget is remaining?"),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
    )
    assert "saved_plan_budget" in res.missing_context
    assert "first" in res.answer.lower() or "budget" in res.answer.lower()


def test_itinerary_editing_preview_move_duration_and_lock_preservation(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{(tmp_path / 'edit_v2.db').as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client_a, TestClient(create_app(settings=settings)) as client_b:
        plan_id, plan = _bootstrap_plan(client_a)
        assert client_b.post("/api/auth/guest", json={"name": "User B"}).status_code == 200

        d1_attrs = [s for s in plan["days"][0]["stops"] if s["role"] == "attraction"]
        first_id = d1_attrs[0]["place"]["place_id"]

        # 1. Keep first two stops unchanged via chat-edit -> locks first 2 stops
        lock_chat = client_a.post(
            f"/api/plans/{plan_id}/chat-edit",
            json={"message": "Keep the first two stops unchanged", "active_day_number": 1},
        )
        assert lock_chat.status_code == 200
        d1_after_lock = [s for s in lock_chat.json()["plan"]["days"][0]["stops"] if s["role"] == "attraction"]
        assert d1_after_lock[0]["locked"] is True
        if len(d1_after_lock) > 1:
            assert d1_after_lock[1]["locked"] is True

        # 2. Trying to remove or move a locked stop rejects cleanly
        rem_locked = client_a.post(
            f"/api/plans/{plan_id}/edit",
            json={"action": "remove_stop", "day_number": 1, "place_id": first_id},
        )
        assert rem_locked.status_code == 400
        assert "locked" in rem_locked.json()["detail"].lower()

        # 3. Changing pace via edit-preview returns diff WITHOUT mutating stored plan version
        v_before = lock_chat.json()["plan"]["version"]
        prev_res = client_a.post(
            f"/api/plans/{plan_id}/chat-edit",
            json={"message": "Make tomorrow less tiring", "active_day_number": 1, "preview_only": True},
        )
        assert prev_res.status_code == 200
        prev_body = prev_res.json()
        assert prev_body["pending_confirmation"] is True
        assert prev_body["preview_diff"]["applied"] is False
        assert d1_after_lock[0]["place"]["name"] in prev_body["preview_diff"]["preserved_locked_names"]
        # Stored DB plan must remain at v_before
        stored = client_a.get(f"/api/plans/{plan_id}").json()
        assert stored["version"] == v_before

        # 4. Update duration on Day 2 unlocked stop cleanly
        d2_attrs = [s for s in stored["days"][1]["stops"] if s["role"] == "attraction"]
        d2_stop_id = d2_attrs[0]["place"]["place_id"]
        dur_res = client_a.post(
            f"/api/plans/{plan_id}/edit",
            json={"action": "update_duration", "day_number": 2, "place_id": d2_stop_id, "duration_min": 45},
        )
        assert dur_res.status_code == 200
        updated_d2_stop = next(s for s in dur_res.json()["days"][1]["stops"] if s["place"]["place_id"] == d2_stop_id)
        assert updated_d2_stop["duration_min"] == 45

        # 5. Move Day 2 stop to Day 3 cleanly via edit-preview then apply
        mv_prev = client_a.post(
            f"/api/plans/{plan_id}/edit-preview",
            json={"action": "move_stop", "day_number": 2, "target_day_number": 3, "place_id": d2_stop_id},
        )
        if mv_prev.status_code == 200:
            assert mv_prev.json()["applied"] is False
            mv_apply = client_a.post(
                f"/api/plans/{plan_id}/edit",
                json={"action": "move_stop", "day_number": 2, "target_day_number": 3, "place_id": d2_stop_id},
            )
            assert mv_apply.status_code == 200
            d3_ids = {s["place"]["place_id"] for s in mv_apply.json()["days"][2]["stops"]}
            assert d2_stop_id in d3_ids

        # 6. Unlock & preserve check on User B ownership
        assert (
            client_b.post(
                f"/api/plans/{plan_id}/edit-preview",
                json={"action": "unlock_stop", "day_number": 1, "place_id": first_id},
            ).status_code
            == 403
        )


def test_assistant_grounded_live_weather_when_available() -> None:
    places = load_places("jaipur")
    cfg = load_city_config("jaipur")
    safety = load_city_safety(cfg)
    res = answer_travel_query(
        req=AssistantQueryRequest(city_id="jaipur", message="Can I follow today's itinerary in this weather?"),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
        weather_fetcher=lambda _lat, _lon: "32°C, Clear sky, day high 35°C, max rain chance 5% (Open-Meteo live check)",
    )
    assert "weather:open-meteo" in res.context_used
    assert "live_weather_feed" not in res.missing_context
    assert "32°C" in res.answer


def test_assistant_varied_intents_and_non_repetitive_suggestions() -> None:
    from app.models.assistant import AssistantHistoryTurn

    places = load_places("jaipur")
    cfg = load_city_config("jaipur")
    safety = load_city_safety(cfg)

    hi = answer_travel_query(
        req=AssistantQueryRequest(city_id="jaipur", message="Hi"),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
    )
    assert hi.intent == "greeting"
    assert hi.suggested_places == []

    safe = answer_travel_query(
        req=AssistantQueryRequest(city_id="jaipur", message="Any scam warnings or safety helplines?"),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
    )
    assert safe.intent == "safety_info"
    assert "112" in safe.answer or "100" in safe.answer

    markets = answer_travel_query(
        req=AssistantQueryRequest(city_id="jaipur", message="Where should I go shopping in local bazaars?"),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
    )
    assert markets.intent == "nearby_free_time"
    first_ids = {sp.place.place_id for sp in markets.suggested_places}
    assert first_ids

    more = answer_travel_query(
        req=AssistantQueryRequest(
            city_id="jaipur",
            message="Suggest something else",
            history=[
                AssistantHistoryTurn(role="user", text="Where should I go shopping in local bazaars?"),
                AssistantHistoryTurn(role="assistant", text=markets.answer),
            ],
            excluded_place_ids=list(first_ids),
        ),
        plan=None,
        budget=None,
        safety=safety,
        all_places=places,
        city_cfg=cfg,
    )
    second_ids = {sp.place.place_id for sp in more.suggested_places}
    assert second_ids
    assert first_ids.isdisjoint(second_ids)

    amber = next((p for p in places if "amber fort" in p.name.lower()), None)
    if amber:
        named = answer_travel_query(
            req=AssistantQueryRequest(city_id="jaipur", message=f"Tell me about {amber.name}"),
            plan=None,
            budget=None,
            safety=safety,
            all_places=places,
            city_cfg=cfg,
        )
        assert named.intent == "place_lookup"
        assert named.suggested_places and named.suggested_places[0].place.place_id == amber.place_id
