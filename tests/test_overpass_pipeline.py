"""Unit tests for geographic utilities and Overpass cleaning/deduplication pipeline."""

from __future__ import annotations

from pathlib import Path

from app.config.city_loader import load_city_config
from app.models.place import PlaceCategory
from app.services.geo import assign_zone, haversine_meters
from app.services.overpass_pipeline import (
    build_overpass_query,
    clean_overpass_payload,
    generate_verify_markdown,
)


def test_haversine_meters_known_points() -> None:
    assert haversine_meters(26.9239, 75.8267, 26.9239, 75.8267) == 0.0
    # Hawa Mahal to City Palace Jaipur (~350m - 420m)
    dist = haversine_meters(26.9239, 75.8267, 26.9258, 75.8237)
    assert 300.0 <= dist <= 450.0


def test_assign_zone_uses_address_or_centroid() -> None:
    cfg = load_city_config("jaipur")
    assert assign_zone(26.91, 75.80, {"addr:suburb": "Bani Park"}, cfg) == "Bani Park & Station"
    assert assign_zone(26.9855, 75.8513, {}, cfg) == "Amer & Jal Mahal"
    # Corner inside bbox far from named zone centroids falls back to default_area
    assert assign_zone(26.755, 75.685, {}, cfg) == cfg.default_area


def test_build_overpass_query_uses_city_bbox() -> None:
    cfg = load_city_config("jaipur")
    query = build_overpass_query(cfg)
    assert cfg.bbox.to_overpass_str() in query
    assert "out center tags;" in query


def test_clean_overpass_payload_dedup_and_honesty() -> None:
    cfg = load_city_config("jaipur")
    sample_payload = {
        "elements": [
            # Duplicate monument: way with wikidata + node with opening_hours within ~50m
            {
                "type": "way",
                "id": 1001,
                "center": {"lat": 26.9239, "lon": 75.8267},
                "tags": {
                    "name": "Hawa Mahal",
                    "historic": "palace",
                    "wikidata": "Q734690",
                },
            },
            {
                "type": "node",
                "id": 1002,
                "lat": 26.9240,
                "lon": 75.8268,
                "tags": {
                    "name": "Hawa Mahal",
                    "tourism": "attraction",
                    "opening_hours": "Mo-Su 09:00-17:00",
                    "phone": "+91 141 2618862",
                },
            },
            # Subset-name duplicate within 60m (Albert Hall + Albert Hall Museum)
            {
                "type": "node",
                "id": 1003,
                "lat": 26.9117,
                "lon": 75.8195,
                "tags": {
                    "name": "एल्बर्ट हॉल",
                    "name:en": "Albert Hall",
                    "tourism": "museum",
                    "wikidata": "Q4710411",
                },
            },
            {
                "type": "way",
                "id": 1004,
                "center": {"lat": 26.9117, "lon": 75.8195},
                "tags": {
                    "name": "Albert Hall Museum",
                    "tourism": "museum",
                    "opening_hours": "Mo-Su 09:00-20:00",
                },
            },
            # Preserve local Latin name 'Jal Mahal' over name:en 'Lake Palace'
            {
                "type": "way",
                "id": 1005,
                "center": {"lat": 26.9534, "lon": 75.8461},
                "tags": {
                    "name": "Jal Mahal",
                    "name:en": "Lake Palace",
                    "historic": "castle",
                    "tourism": "attraction",
                    "wikidata": "Q2757538",
                },
            },
            # Stay without hours -> hours_is_estimate=True
            {
                "type": "node",
                "id": 2001,
                "lat": 26.9242,
                "lon": 75.7924,
                "tags": {
                    "name": "Sample Heritage Haveli",
                    "tourism": "hotel",
                    "addr:street": "Station Road",
                },
            },
            # Student PG must be excluded from tourist stays
            {
                "type": "node",
                "id": 2002,
                "lat": 26.8888,
                "lon": 75.7965,
                "tags": {
                    "name": "Sample Boy's PG",
                    "tourism": "hostel",
                },
            },
            # Free park explicitly tagged fee=no
            {
                "type": "way",
                "id": 3001,
                "center": {"lat": 26.8990, "lon": 75.8185},
                "tags": {
                    "name": "Central Park Jaipur",
                    "leisure": "park",
                    "fee": "no",
                },
            },
            # Generic residential colony park must be filtered out
            {
                "type": "node",
                "id": 3002,
                "lat": 26.9240,
                "lon": 75.8045,
                "tags": {
                    "name": "XYZ park",
                    "leisure": "park",
                    "opening_hours": "24/7",
                },
            },
            # Food item with 24:00 OSM close time
            {
                "type": "node",
                "id": 4001,
                "lat": 26.9150,
                "lon": 75.8190,
                "tags": {
                    "name": "Lassiwala",
                    "amenity": "fast_food",
                    "cuisine": "indian;lassi",
                    "opening_hours": "07:00-24:00",
                },
            },
            # Broken OSM closing time ('09:00-5:00') falls back to estimate
            {
                "type": "node",
                "id": 4002,
                "lat": 26.9600,
                "lon": 75.8300,
                "tags": {
                    "name": "Sample Zoo",
                    "tourism": "zoo",
                    "opening_hours": "Mo-Su 09:00-5:00",
                },
            },
            # Out-of-bounds point (Delhi) must be excluded
            {
                "type": "node",
                "id": 9001,
                "lat": 28.6139,
                "lon": 77.2090,
                "tags": {"name": "India Gate", "historic": "monument"},
            },
            # Unnamed element must be excluded
            {
                "type": "node",
                "id": 9002,
                "lat": 26.9200,
                "lon": 75.8200,
                "tags": {"amenity": "restaurant"},
            },
        ]
    }

    places = clean_overpass_payload(sample_payload, cfg)
    names = [p.name for p in places]
    assert names.count("Hawa Mahal") == 1
    assert sum("Albert Hall" in n for n in names) == 1
    assert "Jal Mahal" in names
    assert "India Gate" not in names
    assert "Sample Boy's PG" not in names
    assert "XYZ park" not in names
    assert len(places) == 7

    hawa = next(p for p in places if p.name == "Hawa Mahal")
    assert hawa.wikidata_id == "Q734690"
    assert hawa.opening_hours_osm == "Mo-Su 09:00-17:00"
    assert hawa.hours_is_estimate is False
    assert hawa.phone == "+91 141 2618862"
    assert hawa.entry_fee_inr is None

    haveli = next(p for p in places if p.name == "Sample Heritage Haveli")
    assert haveli.category == PlaceCategory.STAY
    assert haveli.stay_tier == "heritage_haveli"
    assert haveli.hours_is_estimate is True
    assert "typical_hours" in haveli.estimated_fields

    park = next(p for p in places if p.name == "Central Park Jaipur")
    assert park.entry_fee_inr == 0
    assert park.price_is_estimate is False

    lassi = next(p for p in places if p.name == "Lassiwala")
    assert lassi.typical_close_time == "23:59"
    assert lassi.hours_is_estimate is False

    zoo = next(p for p in places if p.name == "Sample Zoo")
    assert zoo.hours_is_estimate is True
    assert zoo.typical_close_time > zoo.typical_open_time

    # Determinism check
    assert clean_overpass_payload(sample_payload, cfg) == places


def test_generate_verify_markdown_caps_buckets(tmp_path: Path) -> None:
    cfg = load_city_config("jaipur")
    raw = {
        "elements": [
            {
                "type": "node",
                "id": i,
                "lat": 26.92 + (i * 0.0005),
                "lon": 75.82,
                "tags": {"name": f"Monument {i}", "historic": "monument"},
            }
            for i in range(1, 36)
        ]
        + [
            {
                "type": "node",
                "id": 100 + i,
                "lat": 26.90 + (i * 0.0005),
                "lon": 75.80,
                "tags": {"name": f"Cafe {i}", "amenity": "cafe", "cuisine": "coffee"},
            }
            for i in range(1, 21)
        ]
        + [
            {
                "type": "node",
                "id": 200 + i,
                "lat": 26.93 + (i * 0.0005),
                "lon": 75.79,
                "tags": {"name": f"Hotel {i}", "tourism": "hotel", "stars": "3"},
            }
            for i in range(1, 21)
        ]
    }
    places = clean_overpass_payload(raw, cfg)
    out_md = tmp_path / "VERIFY_ME.md"
    count = generate_verify_markdown(places, cfg, out_md)
    assert count == 60
    text = out_md.read_text(encoding="utf-8")
    assert "Total items to verify: 60" in text


def test_noise_filtering_chain_rejection_and_osm_weekday_hours() -> None:
    from app.services.overpass_pipeline import parse_osm_opening_hours

    open_t, close_t, is_est, by_day, closed = parse_osm_opening_hours(
        "Mo-Su 09:00-18:30; Tu off", "monument"
    )
    assert (open_t, close_t, is_est) == ("09:00", "18:30", False)
    assert closed == [1]
    assert by_day["Tu"] == "closed"
    assert by_day["Mo"] == "09:00-18:30"

    open_t2, close_t2, is_est2, by_day2, closed2 = parse_osm_opening_hours(
        "Mo-Sa 09:30-17:00", "museum"
    )
    assert (open_t2, close_t2, is_est2) == ("09:30", "17:00", False)
    assert closed2 == [6]
    assert by_day2["Su"] == "closed"

    cfg = load_city_config("jaipur")
    noisy_payload = {
        "elements": [
            {"type": "node", "id": 1, "lat": 26.92, "lon": 75.82, "tags": {"name": "Big Bazar", "shop": "mall"}},
            {"type": "node", "id": 2, "lat": 26.92, "lon": 75.82, "tags": {"name": "Starbucks", "amenity": "cafe"}},
            {"type": "node", "id": 3, "lat": 26.92, "lon": 75.82, "tags": {"name": "Fusion Business Solutions Pvt. Ltd.", "amenity": "place_of_worship"}},
            {"type": "node", "id": 4, "lat": 26.92, "lon": 75.82, "tags": {"name": "Shiv Mandir", "amenity": "place_of_worship"}},
            {"type": "node", "id": 5, "lat": 26.9373, "lon": 75.8155, "tags": {"name": "Nahargah Fort", "historic": "fort"}},
        ]
    }
    cleaned = clean_overpass_payload(noisy_payload, cfg)
    names = [p.name for p in cleaned]
    assert names == ["Nahargarh Fort"]
    assert cleaned[0].is_must_see is True
    assert cleaned[0].is_evening_experience is True
    assert cleaned[0].verified is False
