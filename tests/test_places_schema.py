"""Tests for the unified Place schema, CityConfig loader, and Jaipur dataset gate."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config.city_loader import list_city_ids, load_city_config
from app.models.place import (
    BestTimeOfDay,
    BudgetTier,
    ConfidenceLevel,
    OsmType,
    Place,
    PlaceCategory,
)
from app.services.overpass_pipeline import validate_city_dataset
from app.services.place_loader import load_places


def _sample_place(**overrides) -> Place:
    base = dict(
        place_id="jaipur-attraction-hawa-mahal-w1",
        city="jaipur",
        name="Hawa Mahal",
        name_local="हवा महल",
        category=PlaceCategory.ATTRACTION,
        subcategory="fort_palace",
        lat=26.9239,
        lon=75.8267,
        area="Walled City / Pink City",
        address="Hawa Mahal Rd, Badi Choupad",
        vibes=["heritage", "photography"],
        suitable_groups=["solo", "couple", "family", "group"],
        stay_tier="",
        diet_tags=[],
        budget_tier=BudgetTier.MID,
        price_min_inr=None,
        price_max_inr=None,
        entry_fee_inr=None,
        price_is_estimate=True,
        opening_hours_osm="Mo-Su 09:00-17:00",
        typical_open_time="09:00",
        typical_close_time="17:00",
        hours_is_estimate=False,
        best_time_of_day=BestTimeOfDay.MORNING,
        estimated_duration_min=60,
        phone="",
        website="",
        wikidata_id="Q734690",
        wikimedia_commons="",
        image_attribution="",
        osm_type=OsmType.WAY,
        osm_id=1,
        osm_tags_summary='{"historic": "palace"}',
        short_description="Fort Palace in Walled City / Pink City.",
        estimated_fields=["entry_fee", "duration", "crowd_level"],
        popularity_rank_score=50,
        source="osm:overpass",
        verified=False,
        last_verified_date="",
        confidence=ConfidenceLevel.HIGH,
    )
    base.update(overrides)
    return Place(**base)


def test_city_config_loader_finds_jaipur() -> None:
    cities = list_city_ids()
    assert "jaipur" in cities
    cfg = load_city_config("jaipur")
    assert cfg.display_name == "Jaipur"
    assert cfg.bbox.contains(26.9239, 75.8267)
    assert not cfg.bbox.contains(28.6139, 77.2090)  # New Delhi is outside Jaipur bbox


def test_place_csv_roundtrip() -> None:
    place = _sample_place()
    row = place.to_csv_row()
    restored = Place.from_csv_row(row)
    assert restored == place


def test_place_provenance_validators() -> None:
    with pytest.raises(ValidationError):
        _sample_place(verified=True, last_verified_date="")

    with pytest.raises(ValidationError):
        _sample_place(verified=False, last_verified_date="2026-11-26")

    with pytest.raises(ValidationError):
        _sample_place(opening_hours_osm="", hours_is_estimate=False, verified=False)

    with pytest.raises(ValidationError):
        _sample_place(price_min_inr=500, price_max_inr=200)

    with pytest.raises(ValidationError):
        _sample_place(category=PlaceCategory.FOOD, stay_tier="budget")


def test_jaipur_dataset_passes_m0_gate() -> None:
    report = validate_city_dataset("jaipur")
    assert report.passed, f"Validation failed: {report.errors}"
    assert report.total_places >= 150
    assert report.counts_by_category.get("attraction", 0) >= 20
    assert report.counts_by_category.get("food", 0) >= 20
    assert report.counts_by_category.get("stay", 0) >= 20

    places = load_places("jaipur")
    osm_places = [p for p in places if p.category != PlaceCategory.TIP]
    tip_places = [p for p in places if p.category == PlaceCategory.TIP]
    assert len(osm_places) == report.total_places
    assert all(p.source == "osm:overpass" for p in osm_places)
    assert all(
        (not p.verified and p.last_verified_date == "") or (p.verified and bool(p.last_verified_date))
        for p in places
    )
    assert report.verified_count == report.total_places
    assert len(tip_places) >= 10
    assert all(p.source == "curated:raahi" for p in tip_places)

    with_media = [p for p in osm_places if p.wikimedia_commons.startswith("https://")]
    assert len(with_media) >= 10
    assert all(bool(p.image_attribution) for p in with_media)


def test_all_cities_have_unique_famous_wikimedia_photos() -> None:
    seen_urls: set[str] = set()
    for city_id in list_city_ids():
        places = load_places(city_id)
        assert places, f"Expected places for {city_id}"
        with_media = [p for p in places if p.wikimedia_commons]
        assert len(with_media) >= 5, f"Expected famous places with photos in {city_id}"
        for place in with_media:
            assert place.wikimedia_commons.startswith("https://"), (
                f"{city_id}/{place.place_id} invalid Wikimedia URL scheme"
            )
            assert "wikimedia.org" in place.wikimedia_commons, (
                f"{city_id}/{place.place_id} expected Wikimedia-hosted URL"
            )
            assert bool(place.image_attribution.strip()), (
                f"{city_id}/{place.place_id} missing photo attribution"
            )
            assert place.wikimedia_commons not in seen_urls, (
                f"Duplicate image URL found on {city_id}/{place.place_id}: {place.wikimedia_commons}"
            )
            seen_urls.add(place.wikimedia_commons)
