"""Unit and integration tests for Milestone 2 unified recommender and explanations."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.config.city_loader import load_city_config
from app.config.recommender_config import (
    RecommenderConfig,
    RecommenderWeights,
    load_recommender_config,
)
from app.config.settings import Settings
from app.llm.explanation_phrasing import phrase_why_this
from app.main import create_app
from app.models.place import PlaceCategory
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    StayTierPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
    VibeTag,
)
from app.recommender.engine import recommend_places, score_place
from app.services.place_loader import load_places


def _family_senior_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=3,
        group_type=TravelGroupType.FAMILY,
        group_size=4,
        has_seniors=True,
        budget_tier=BudgetTierPref.MID,
        daily_budget_inr=12000,
        vibes=[VibeTag.SPIRITUAL, VibeTag.HERITAGE],
        pace=TripPace.RELAXED,
        mobility=MobilityNeed.ACCESSIBLE,
        diet=DietPreference.VEG,
        stay_tier=StayTierPref.HERITAGE_HAVELI,
    )


def _solo_backpacker_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=2,
        group_type=TravelGroupType.SOLO,
        group_size=1,
        budget_tier=BudgetTierPref.BUDGET,
        daily_budget_inr=1800,
        vibes=[VibeTag.PHOTOGRAPHY, VibeTag.SHOPPING],
        pace=TripPace.PACKED,
        mobility=MobilityNeed.ACTIVE,
        diet=DietPreference.ANY,
        stay_tier=StayTierPref.HOSTEL,
    )


def _luxury_nightlife_profile() -> TripProfileInput:
    return TripProfileInput(
        city_id="jaipur",
        duration_days=4,
        group_type=TravelGroupType.GROUP,
        group_size=4,
        budget_tier=BudgetTierPref.LUXURY,
        daily_budget_inr=36000,
        vibes=[VibeTag.NIGHTLIFE, VibeTag.FOOD],
        pace=TripPace.MODERATE,
        mobility=MobilityNeed.MODERATE,
        diet=DietPreference.NON_VEG,
        stay_tier=StayTierPref.LUXURY,
    )


def test_recommender_weights_load_from_config() -> None:
    cfg = load_recommender_config()
    total = (
        cfg.weights.vibe_match
        + cfg.weights.budget_fit
        + cfg.weights.group_and_mobility
        + cfg.weights.diet_and_style
        + cfg.weights.location_proximity
        + cfg.weights.prominence_richness
        + cfg.weights.data_trust
    )
    assert abs(total - 1.0) < 1e-6


def test_sample_profiles_produce_sensible_different_top_results() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")

    family = _family_senior_profile()
    solo = _solo_backpacker_profile()
    luxury = _luxury_nightlife_profile()

    # 1. Stays differ dramatically across hostel vs haveli vs luxury
    fam_stays, *_ = recommend_places(places, family, city_cfg, category=PlaceCategory.STAY, limit=5)
    solo_stays, *_ = recommend_places(places, solo, city_cfg, category=PlaceCategory.STAY, limit=5)
    lux_stays, *_ = recommend_places(places, luxury, city_cfg, category=PlaceCategory.STAY, limit=5)

    assert all(sp.place.stay_tier != "hostel" for sp in fam_stays[:3])
    assert any(sp.place.stay_tier == "heritage_haveli" for sp in fam_stays[:3])
    assert all(sp.place.stay_tier == "hostel" for sp in solo_stays[:3])
    assert all(sp.place.stay_tier == "luxury" for sp in lux_stays[:3])
    assert {sp.place.place_id for sp in solo_stays[:3]}.isdisjoint(
        {sp.place.place_id for sp in lux_stays[:3]}
    )

    # 2. Attractions adapt to spiritual/accessible family vs photography/shopping backpacker
    fam_attr, *_ = recommend_places(places, family, city_cfg, category=PlaceCategory.ATTRACTION, limit=8)
    solo_attr, *_ = recommend_places(places, solo, city_cfg, category=PlaceCategory.ATTRACTION, limit=8)
    assert any(sp.place.subcategory == "temple_spiritual" for sp in fam_attr[:5])
    assert [sp.place.place_id for sp in fam_attr[:5]] != [sp.place.place_id for sp in solo_attr[:5]]

    # 3. Food adapts to veg family vs luxury/nightlife friends
    fam_food, *_ = recommend_places(
        places, family, city_cfg, category=PlaceCategory.FOOD, diet_filter=DietPreference.VEG, limit=8
    )
    assert all("chicken" not in sp.place.name.lower() and "mutton" not in sp.place.name.lower() for sp in fam_food)

    # 4. Curated tips are scored by the same recommender
    fam_tips, *_ = recommend_places(places, family, city_cfg, category=PlaceCategory.TIP, limit=5)
    assert len(fam_tips) == 5
    assert all(sp.place.category == PlaceCategory.TIP for sp in fam_tips)


def test_explanations_cite_real_computed_factors_and_respect_custom_weights() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    amber = next(p for p in places if "Amber Fort" in p.name and p.category == PlaceCategory.ATTRACTION)
    profile = _family_senior_profile()

    cfg = load_recommender_config()
    scored = score_place(
        place=amber,
        profile=profile,
        config=cfg,
        anchor_lat=city_cfg.center.lat,
        anchor_lon=city_cfg.center.lon,
        anchor_name="Jaipur center",
    )
    assert abs(sum(f.contribution for f in scored.factors) - scored.base_score) < 0.08
    top_factor = max(scored.factors, key=lambda f: f.contribution)
    assert top_factor.detail.rstrip(".") in scored.why_this
    assert "pts" not in scored.why_this.lower()
    assert "(+" not in scored.why_this

    # Changing config weights must deterministically change the score (not hardcoded)
    proximity_heavy = RecommenderConfig(
        weights=RecommenderWeights(
            vibe_match=0.05,
            budget_fit=0.05,
            group_and_mobility=0.05,
            diet_and_style=0.05,
            location_proximity=0.70,
            prominence_richness=0.05,
            data_trust=0.05,
        )
    )
    scored_prox = score_place(
        place=amber,
        profile=profile,
        config=proximity_heavy,
        anchor_lat=city_cfg.center.lat,
        anchor_lon=city_cfg.center.lon,
        anchor_name="Jaipur center",
    )
    assert scored_prox.score != scored.score


def test_demo_mode_deprioritizes_unverified_and_spatial_anchor_shifts_food() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    amber = next(p for p in places if "Amber Fort" in p.name and p.category == PlaceCategory.ATTRACTION)
    verified_clone = amber.model_copy(
        update={
            "place_id": "jaipur-attraction-verified-test",
            "verified": True,
            "last_verified_date": "2026-11-26",
        }
    )
    unverified_peer = amber.model_copy(
        update={
            "place_id": "jaipur-attraction-unverified-test",
            "verified": False,
            "last_verified_date": "",
        }
    )

    ranked_demo, *_ = recommend_places(
        [unverified_peer, verified_clone],
        _family_senior_profile(),
        city_cfg,
        demo_mode=True,
        limit=2,
    )
    assert ranked_demo[0].place.place_id == "jaipur-attraction-verified-test"
    assert ranked_demo[1].demo_penalty_applied > 0
    assert "unverified" in ranked_demo[1].why_this.lower()

    # Spatial anchor near Amber Fort puts closer food options at lower distance_km
    near_amber_food, *_ = recommend_places(
        places,
        _solo_backpacker_profile(),
        city_cfg,
        category=PlaceCategory.FOOD,
        anchor_place=amber,
        limit=5,
    )
    assert any(sp.distance_km <= 5.5 for sp in near_amber_food)


def test_llm_explanation_phrasing_falls_back_cleanly() -> None:
    places = load_places("jaipur")
    city_cfg = load_city_config("jaipur")
    amber = next(p for p in places if "Amber Fort" in p.name)
    scored = score_place(
        place=amber,
        profile=_family_senior_profile(),
        config=load_recommender_config(),
        anchor_lat=city_cfg.center.lat,
        anchor_lon=city_cfg.center.lon,
        anchor_name="Jaipur center",
    )

    cfg = Settings(llm_api_key="test-key", database_url="sqlite:///:memory:")
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": "Fits your heritage vibes (+22.5) right in Amer."}}]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("app.llm.explanation_phrasing.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_resp
        text, mode = phrase_why_this(
            amber, _family_senior_profile(), scored.factors, scored.distance_km, settings=cfg, allow_llm=True
        )
        assert mode == "llm"
        assert "heritage" in text.lower()

    with patch("app.llm.explanation_phrasing.httpx.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.side_effect = RuntimeError("timeout")
        text_fb, mode_fb = phrase_why_this(
            amber, _family_senior_profile(), scored.factors, scored.distance_km, settings=cfg, allow_llm=True
        )
        assert mode_fb == "template"
        assert amber.area in text_fb
        assert "pts" not in text_fb.lower()
        assert "(+" not in text_fb


def test_recommendations_api_all_four_categories_and_saved_profile(tmp_path: Path) -> None:
    db_file = tmp_path / "m2_api.db"
    settings = Settings(database_url=f"sqlite:///{db_file.as_posix()}", llm_api_key="")
    with TestClient(create_app(settings=settings)) as client:
        assert client.post("/api/auth/guest", json={}).status_code == 200
        # Save a solo hostel profile
        save_res = client.post(
            "/api/profiles",
            json=_solo_backpacker_profile().model_dump(mode="json"),
        )
        assert save_res.status_code == 201
        profile_id = save_res.json()["profile_id"]

        anchors_res = client.get("/api/recommendations/anchors?city_id=jaipur")
        assert anchors_res.status_code == 200
        anchors = anchors_res.json()
        assert len(anchors) >= 5
        anchor_id = anchors[0]["place_id"]

        for cat in ("attraction", "stay", "food", "tip"):
            res = client.get(
                f"/api/recommendations?city_id=jaipur&profile_id={profile_id}&category={cat}&demo_mode=true&limit=5"
            )
            assert res.status_code == 200
            data = res.json()
            assert data["category"] == cat
            assert data["demo_mode"] is True
            assert len(data["results"]) >= 3
            assert all(item["place"]["category"] == cat for item in data["results"])
            assert all(item["why_this"] for item in data["results"])

        # Food near anchor via POST
        post_res = client.post(
            "/api/recommendations",
            json={
                "city_id": "jaipur",
                "profile_id": profile_id,
                "category": "food",
                "anchor_place_id": anchor_id,
                "limit": 4,
            },
        )
        assert post_res.status_code == 200
        assert post_res.json()["anchor_name"] == anchors[0]["name"]
