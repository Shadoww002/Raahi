"""Tests for NL preference parsing on 10+ diverse inputs and LLM fallback behavior."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest

from app.config.settings import Settings
from app.llm.profile_parser import parse_natural_language_profile, parse_profile_rule_based
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    ParserMode,
    SeasonPref,
    StayTierPref,
    TravelGroupType,
    TripPace,
    VibeTag,
)

# 10 distinct realistic traveler prompts verifying Milestone 1 acceptance criteria
TEN_TEST_CASES = [
    pytest.param(
        "3 days in Jaipur with parents, love forts and street food, relaxed pace, mid budget",
        {
            "duration_days": 3,
            "group_type": TravelGroupType.FAMILY,
            "has_seniors": True,
            "vibes": {VibeTag.HERITAGE, VibeTag.FOOD},
            "pace": TripPace.RELAXED,
            "budget_tier": BudgetTierPref.MID,
        },
        id="01-parents-heritage-food-relaxed",
    ),
    pytest.param(
        "Solo weekend backpacking trip, hostels, photography and bazaars under ₹4,500",
        {
            "duration_days": 2,
            "group_type": TravelGroupType.SOLO,
            "group_size": 1,
            "stay_tier": StayTierPref.HOSTEL,
            "vibes": {VibeTag.PHOTOGRAPHY, VibeTag.SHOPPING},
            "total_budget_inr": 4500,
            "budget_tier": BudgetTierPref.BUDGET,
        },
        id="02-solo-weekend-hostel-budget",
    ),
    pytest.param(
        "4 friends for 5 days, luxury palace stay, nightlife, rooftop bars and fine dining, ₹1.2 lakh total",
        {
            "duration_days": 5,
            "group_type": TravelGroupType.GROUP,
            "group_size": 4,
            "budget_tier": BudgetTierPref.LUXURY,
            "total_budget_inr": 120000,
            "vibes": {VibeTag.NIGHTLIFE, VibeTag.FOOD},
            "stay_tier": StayTierPref.LUXURY,
        },
        id="03-friends-luxury-lakh-nightlife",
    ),
    pytest.param(
        "2 nights romantic honeymoon couple trip, heritage haveli, sunset views and cafes, moderate pace",
        {
            "duration_days": 3,
            "group_type": TravelGroupType.COUPLE,
            "group_size": 2,
            "stay_tier": StayTierPref.HERITAGE_HAVELI,
            "vibes": {VibeTag.NATURE, VibeTag.FOOD},
            "pace": TripPace.MODERATE,
        },
        id="04-couple-honeymoon-2nights-haveli",
    ),
    pytest.param(
        "4 days family trip with kids and grandparents, wheelchair accessible temples and museums, pure veg",
        {
            "duration_days": 4,
            "group_type": TravelGroupType.FAMILY,
            "has_kids": True,
            "has_seniors": True,
            "mobility": MobilityNeed.ACCESSIBLE,
            "diet": DietPreference.VEG,
            "vibes": {VibeTag.SPIRITUAL, VibeTag.ART_CULTURE},
        },
        id="05-family-kids-grandparents-accessible-veg",
    ),
    pytest.param(
        "1 day whirlwind packed Jaipur tour, cover Amber Fort, Hawa Mahal, Jantar Mantar and Johari Bazaar",
        {
            "duration_days": 1,
            "pace": TripPace.PACKED,
            "vibes": {VibeTag.HERITAGE, VibeTag.SHOPPING},
        },
        id="06-packed-1day-monuments-bazaar",
    ),
    pytest.param(
        "5 days Jain vegetarian couple, spiritual temples and nature gardens in December, ₹3500 per day",
        {
            "duration_days": 5,
            "group_type": TravelGroupType.COUPLE,
            "diet": DietPreference.JAIN,
            "season": SeasonPref.WINTER,
            "daily_budget_inr": 3500,
            "budget_tier": BudgetTierPref.BUDGET,
            "vibes": {VibeTag.SPIRITUAL, VibeTag.NATURE},
        },
        id="07-jain-couple-december-per-day",
    ),
    pytest.param(
        "6 friends visiting in monsoon, active hill treks, cafes, non-veg laal maas, ₹40,000 budget",
        {
            "group_type": TravelGroupType.GROUP,
            "group_size": 6,
            "season": SeasonPref.MONSOON,
            "mobility": MobilityNeed.ACTIVE,
            "diet": DietPreference.NON_VEG,
            "total_budget_inr": 40000,
            "vibes": {VibeTag.NATURE, VibeTag.FOOD},
        },
        id="08-group-monsoon-active-nonveg",
    ),
    pytest.param(
        "One week solo art and culture retreat, quiet cafes, vegan food, comfortable budget",
        {
            "duration_days": 7,
            "group_type": TravelGroupType.SOLO,
            "diet": DietPreference.VEGAN,
            "budget_tier": BudgetTierPref.MID,
            "vibes": {VibeTag.ART_CULTURE, VibeTag.FOOD},
        },
        id="09-week-solo-art-vegan",
    ),
    pytest.param(
        "Just 2 days in Jaipur, show me the highlights",
        {
            "duration_days": 2,
            "budget_tier": BudgetTierPref.MID,
            "pace": TripPace.MODERATE,
            "vibes": {VibeTag.HERITAGE, VibeTag.FOOD},
        },
        id="10-minimal-2day-defaults",
    ),
]


@pytest.mark.parametrize("prompt,expected", TEN_TEST_CASES)
def test_rule_based_parser_ten_inputs(prompt: str, expected: dict) -> None:
    result = parse_profile_rule_based(prompt, city_id="jaipur")
    assert result.parser_mode == ParserMode.RULE_BASED
    profile = result.profile

    for field_name, exp_val in expected.items():
        actual = getattr(profile, field_name)
        if field_name == "vibes":
            assert exp_val.issubset(set(actual)), (
                f"Expected vibes {exp_val} in {actual} for prompt: {prompt!r}"
            )
        else:
            assert actual == exp_val, (
                f"Field {field_name}: got {actual!r}, expected {exp_val!r} for prompt: {prompt!r}"
            )


def test_minimal_input_reports_lower_confidence_and_defaults() -> None:
    res = parse_profile_rule_based("Just 2 days in Jaipur, show me the highlights")
    assert 0.0 < res.parse_confidence < 0.5
    assert "duration_days" in res.matched_fields
    assert "budget" in res.defaulted_fields
    assert "vibes" in res.defaulted_fields


def test_llm_mode_validates_json_and_falls_back_on_error() -> None:
    cfg = Settings(llm_api_key="test-key", database_url="sqlite:///:memory:")

    # 1. Valid LLM JSON response -> parser_mode == LLM
    valid_llm_json = json.dumps(
        {
            "duration_days": 4,
            "group_type": "couple",
            "group_size": 2,
            "has_seniors": False,
            "has_kids": False,
            "budget_tier": "mid",
            "total_budget_inr": 25000,
            "daily_budget_inr": 6250,
            "vibes": ["heritage", "food"],
            "pace": "relaxed",
            "mobility": "moderate",
            "diet": "veg",
            "stay_tier": "heritage_haveli",
            "season": "winter",
        }
    )
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "choices": [{"message": {"content": valid_llm_json}}]
    }
    mock_resp.raise_for_status.return_value = None

    with patch("app.llm.profile_parser.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.return_value = mock_resp
        res = parse_natural_language_profile("4 days couple heritage haveli", settings=cfg)
        assert res.parser_mode == ParserMode.LLM
        assert res.profile.duration_days == 4
        assert res.profile.stay_tier == StayTierPref.HERITAGE_HAVELI

    # 2. Broken LLM JSON / network failure -> guaranteed deterministic fallback
    with patch("app.llm.profile_parser.httpx.Client") as mock_client_cls:
        mock_client_cls.return_value.__enter__.return_value.post.side_effect = RuntimeError("API down")
        res_fb = parse_natural_language_profile(
            "3 days with parents, forts and street food, relaxed pace",
            settings=cfg,
        )
        assert res_fb.parser_mode == ParserMode.RULE_BASED
        assert res_fb.profile.duration_days == 3
        assert res_fb.profile.group_type == TravelGroupType.FAMILY
        assert any("fallback" in n.lower() for n in res_fb.notes)


def test_rule_based_parser_detects_rajasthan_cities() -> None:
    cases = [
        ("3 days in Udaipur by the lakes with family", "udaipur"),
        ("Weekend trip to Jodhpur Blue City forts", "jodhpur"),
        ("2 days desert camp in Jaisalmer", "jaisalmer"),
        ("Solo spiritual weekend in Pushkar", "pushkar"),
    ]
    for prompt, expected_city in cases:
        res = parse_profile_rule_based(prompt, city_id="jaipur")
        assert res.profile.city_id == expected_city


def test_rule_based_parser_clamps_extreme_budgets_dates_and_group_sizes() -> None:
    extreme = parse_profile_rule_based(
        "solo backpacker 1 day Rs 5000000 total",
        city_id="jaipur",
    )
    assert extreme.profile.duration_days == 1
    assert 500 <= extreme.profile.daily_budget_inr <= 1_000_000
    assert extreme.profile.total_budget_inr == 5_000_000

    over_bounds = parse_profile_rule_based(
        "30 days with 25 friends for Rs 100 from 2026-12-25 to 2026-12-20",
        city_id="pushkar",
    )
    assert 1 <= over_bounds.profile.duration_days <= 14
    assert 1 <= over_bounds.profile.group_size <= 20
    assert over_bounds.profile.daily_budget_inr >= 500
    if over_bounds.profile.start_date and over_bounds.profile.end_date:
        assert over_bounds.profile.end_date >= over_bounds.profile.start_date
