"""Unit and integration tests for Milestone 5 intercity transport ranking."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config.city_loader import load_city_config
from app.config.settings import Settings
from app.config.transport_config import TransportWeights, load_transport_config
from app.main import create_app
from app.models.profile import (
    BudgetTierPref,
    MobilityNeed,
    SeasonPref,
    TravelGroupType,
    TripProfileInput,
    VibeTag,
)
from app.models.transport import PreferredTransportMode, PricingUnit
from app.services.transport_service import (
    find_origin,
    load_transport_catalog,
    rank_transport_options,
)


def _solo_budget_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=3,
        group_type=TravelGroupType.SOLO,
        group_size=1,
        budget_tier=BudgetTierPref.BUDGET,
        daily_budget_inr=1800,
        vibes=[VibeTag.HERITAGE, VibeTag.FOOD],
        season=SeasonPref.POST_MONSOON,
    )


def _family_senior_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=4,
        group_type=TravelGroupType.FAMILY,
        group_size=4,
        has_seniors=True,
        mobility=MobilityNeed.ACCESSIBLE,
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=14000,
        vibes=[VibeTag.SPIRITUAL, VibeTag.HERITAGE],
        season=SeasonPref.WINTER,
    )


def _short_mid_profile(days: int = 3) -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=days,
        group_type=TravelGroupType.COUPLE,
        group_size=2,
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=9000,
        vibes=[VibeTag.HERITAGE, VibeTag.PHOTOGRAPHY],
        season=SeasonPref.POST_MONSOON,
    )


def test_transport_weights_config_valid_and_rejects_bad_sum() -> None:
    cfg = load_transport_config()
    total = (
        cfg.weights.budget_fit
        + cfg.weights.comfort_score
        + cfg.weights.duration_efficiency
        + cfg.weights.season_weather_fit
        + cfg.weights.safety_rating
        + cfg.weights.preference_match
    )
    assert abs(total - 1.0) < 1e-6

    with pytest.raises(ValidationError):
        TransportWeights(
            budget_fit=0.5,
            comfort_score=0.5,
            duration_efficiency=0.5,
            season_weather_fit=0.1,
            safety_rating=0.1,
            preference_match=0.1,
        )


def test_curated_catalog_provenance_and_deep_links() -> None:
    city_cfg = load_city_config("jaipur")
    catalog = load_transport_catalog(city_cfg)

    assert catalog.city_id == "jaipur"
    assert len(catalog.arrival_hubs) == 3
    origin_ids = [o.origin_id for o in catalog.origins]
    assert origin_ids == ["delhi", "mumbai", "bengaluru", "ahmedabad", "udaipur"]

    for origin in catalog.origins:
        assert len(origin.options) >= 2
        for opt in origin.options:
            assert opt.verified is False
            assert opt.source == "curated:raahi"
            assert opt.price_max_inr >= opt.price_min_inr
            assert opt.door_to_door_hours >= opt.duration_hours
            assert opt.deep_link.startswith("https://")
            if opt.secondary_link:
                assert opt.secondary_link.startswith("https://")


def test_solo_budget_vs_family_seniors_from_delhi() -> None:
    catalog = load_transport_catalog(load_city_config("jaipur"))
    delhi = find_origin(catalog, "delhi")
    assert delhi is not None

    solo_ranked, _ = rank_transport_options(
        catalog=catalog,
        origin=delhi,
        profile=_solo_budget_profile(),
    )
    solo_by_id = {r.option.option_id: r for r in solo_ranked}
    assert solo_ranked[0].option.mode.value == "train"
    assert solo_by_id["del-train-express"].score > solo_by_id["del-flight"].score
    assert all(r.is_estimate for r in solo_ranked)
    assert all(
        r.why_this and "pts" not in r.why_this.lower() and "(+" not in r.why_this
        for r in solo_ranked
    )

    family_ranked, _ = rank_transport_options(
        catalog=catalog,
        origin=delhi,
        profile=_family_senior_profile(),
    )
    family_by_id = {r.option.option_id: r for r in family_ranked}
    # For a family of 4 with seniors/accessible needs, express train & car outrank non-AC sleeper
    assert family_by_id["del-train-express"].score > family_by_id["del-train-budget"].score
    assert family_by_id["del-car-expressway"].score > family_by_id["del-train-budget"].score

    car_res = family_by_id["del-car-expressway"]
    assert car_res.option.pricing_unit == PricingUnit.PER_VEHICLE
    assert car_res.estimated_one_way_per_person_inr == round(
        car_res.estimated_one_way_group_inr / 4
    )


def test_bengaluru_short_trip_favors_flight_and_preferences_shift_scores() -> None:
    catalog = load_transport_catalog(load_city_config("jaipur"))
    blr = find_origin(catalog, "bengaluru")
    assert blr is not None

    ranked, _ = rank_transport_options(
        catalog=catalog,
        origin=blr,
        profile=_short_mid_profile(days=3),
    )
    assert ranked[0].option.option_id == "blr-flight"
    assert ranked[0].score > ranked[1].score

    # Explicitly preferring bus on Delhi corridor gives bus options full 1.0 preference_match
    delhi = find_origin(catalog, "delhi")
    assert delhi is not None
    bus_pref_ranked, _ = rank_transport_options(
        catalog=catalog,
        origin=delhi,
        profile=_solo_budget_profile(),
        preferred_mode=PreferredTransportMode.BUS,
    )
    bus_item = next(r for r in bus_pref_ranked if r.option.option_id == "del-bus-volvo")
    bus_pref_factor = next(f for f in bus_item.factors if f.key == "preference_match")
    assert bus_pref_factor.raw_score == 1.0

    # Custom time-first weights shift Delhi rankings toward fastest door-to-door modes
    speed_weights = TransportWeights(
        budget_fit=0.05,
        comfort_score=0.05,
        duration_efficiency=0.70,
        season_weather_fit=0.05,
        safety_rating=0.05,
        preference_match=0.10,
    )
    speed_ranked, used = rank_transport_options(
        catalog=catalog,
        origin=delhi,
        profile=_short_mid_profile(days=2),
        weights_override=speed_weights,
    )
    assert used.duration_efficiency == 0.70
    assert speed_ranked[0].option.option_id == "del-flight"


def test_transport_api_endpoints_and_error_handling(tmp_path: Path) -> None:
    db_file = tmp_path / "m5_transport.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        origins_res = client.get("/api/transport/origins?city_id=jaipur")
        assert origins_res.status_code == 200
        origins_data = origins_res.json()
        assert origins_data["city_id"] == "jaipur"
        assert len(origins_data["origins"]) == 5
        assert len(origins_data["arrival_hubs"]) == 3

        assert client.post("/api/auth/guest", json={}).status_code == 200
        save_res = client.post(
            "/api/profiles",
            json=_solo_budget_profile().model_dump(mode="json"),
        )
        assert save_res.status_code == 201
        profile_id = save_res.json()["profile_id"]

        get_res = client.get(
            f"/api/transport?city_id=jaipur&origin_id=delhi&profile_id={profile_id}&preferred_mode=train"
        )
        assert get_res.status_code == 200
        get_body = get_res.json()
        assert get_body["origin_name"] == "Delhi NCR"
        assert get_body["results"][0]["option"]["mode"] == "train"

        post_res = client.post(
            "/api/transport/rank",
            json={
                "city_id": "jaipur",
                "origin_id": "mumbai",
                "profile": _short_mid_profile(days=3).model_dump(mode="json"),
                "preferred_mode": "any",
            },
        )
        assert post_res.status_code == 200
        post_body = post_res.json()
        assert post_body["origin_id"] == "mumbai"
        top = post_body["results"][0]
        assert len(top["factors"]) == 6
        summed = sum(f["contribution"] for f in top["factors"])
        assert abs(summed - top["score"]) <= 0.25

        bad_origin = client.get("/api/transport?city_id=jaipur&origin_id=mars")
        assert bad_origin.status_code == 404

        bad_city = client.get("/api/transport/origins?city_id=atlantis")
        assert bad_city.status_code == 404
