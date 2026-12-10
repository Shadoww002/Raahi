"""Unit and API tests for Milestone 4 route-corridor food matching."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.settings import Settings
from app.main import create_app
from app.models.profile import DietPreference, TripProfileInput
from app.planner.engine import generate_itinerary
from app.services.place_loader import load_places
from app.services.route_corridor import (
    find_corridor_food_stops,
    point_to_segment_projection,
)


def test_point_to_segment_projection_exact_geometry() -> None:
    dist, t = point_to_segment_projection((5.0, 0.5), (0.0, 0.0), (10.0, 0.0))
    assert abs(dist - 0.5) < 1e-9
    assert abs(t - 0.5) < 1e-9

    # Clamped at start endpoint
    dist0, t0 = point_to_segment_projection((-3.0, 4.0), (0.0, 0.0), (10.0, 0.0))
    assert abs(dist0 - 5.0) < 1e-9
    assert t0 == 0.0


def test_corridor_food_stops_stay_within_radius_and_respect_diet() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    profile = TripProfileInput(city_id="jaipur", duration_days=2, diet=DietPreference.VEG)
    plan = generate_itinerary(places=places, profile=profile, city_cfg=city_cfg)

    day1 = plan.days[0]
    corridor = find_corridor_food_stops(
        day=day1,
        all_places=places,
        profile=profile,
        city_cfg=city_cfg,
        max_corridor_km=0.85,
        limit=6,
    )
    assert len(corridor) >= 1
    assert all(c.corridor_distance_km <= 0.85 for c in corridor)
    assert [c.route_progress for c in corridor] == sorted(c.route_progress for c in corridor)
    assert all("chicken" not in c.place.name.lower() for c in corridor)


def test_map_data_api_endpoint_returns_corridor_food_by_day(tmp_path: Path) -> None:
    db_file = tmp_path / "m4_map.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        gen_res = client.post(
            "/api/plans/generate",
            json={"city_id": "jaipur", "use_osrm": False},
        )
        assert gen_res.status_code == 200
        plan_id = gen_res.json()["plan_id"]

        map_res = client.get(f"/api/plans/{plan_id}/map-data")
        assert map_res.status_code == 200
        payload = map_res.json()
        assert payload["plan"]["plan_id"] == plan_id
        assert "1" in payload["corridor_food_by_day"]
        assert "2" in payload["corridor_food_by_day"]
