"""Curated intercity transport loader and 6-factor transparent ranker.

All math follows docs/concepts/M5-transport-module.md directly so every
recommendation score can be audited down to individual factor weights.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from app.config.city_loader import CityConfig, get_repo_root
from app.config.transport_config import TransportWeights, load_transport_config
from app.models.profile import (
    BudgetTierPref,
    MobilityNeed,
    TravelGroupType,
    TripProfileInput,
)
from app.models.recommendation import ScoreFactorContribution
from app.models.transport import (
    ArrivalHub,
    CityTransportCatalog,
    CuratedTransportOption,
    PreferredTransportMode,
    PricingUnit,
    ScoredTransportOption,
    TransportMode,
    TransportOriginData,
    TransportOriginSummary,
    TransportSubMode,
)

_BUDGET_QUANTILE: dict[BudgetTierPref, float] = {
    BudgetTierPref.BUDGET: 0.25,
    BudgetTierPref.MID: 0.50,
    BudgetTierPref.LUXURY: 0.75,
}

_TIER_ORDINAL: dict[BudgetTierPref, int] = {
    BudgetTierPref.BUDGET: 1,
    BudgetTierPref.MID: 2,
    BudgetTierPref.LUXURY: 3,
}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def load_transport_catalog(
    city_cfg: CityConfig,
    repo_root: Path | None = None,
) -> CityTransportCatalog:
    """Load curated intercity corridors referenced by city_cfg.curated_transport_json."""
    if not city_cfg.curated_transport_json:
        raise FileNotFoundError(
            f"City {city_cfg.city_id!r} has no curated_transport_json configured."
        )
    path = city_cfg.resolve_path(city_cfg.curated_transport_json, repo_root=repo_root or get_repo_root())
    if not path.exists():
        raise FileNotFoundError(f"Transport catalog not found at {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    return CityTransportCatalog.model_validate(raw)


def summarize_origins(catalog: CityTransportCatalog) -> list[TransportOriginSummary]:
    """Build lightweight origin dropdown summaries preserving file order."""
    summaries: list[TransportOriginSummary] = []
    for origin in catalog.origins:
        modes = list(dict.fromkeys(opt.mode for opt in origin.options))
        summaries.append(
            TransportOriginSummary(
                origin_id=origin.origin_id,
                origin_name=origin.origin_name,
                distance_km=origin.distance_km,
                option_count=len(origin.options),
                modes=modes,
            )
        )
    return summaries


def find_origin(catalog: CityTransportCatalog, origin_id: str) -> TransportOriginData | None:
    """Case-insensitive lookup for an origin corridor in the catalog."""
    target = origin_id.strip().lower()
    for origin in catalog.origins:
        if origin.origin_id.lower() == target:
            return origin
    return None


def _estimate_group_costs(
    option: CuratedTransportOption,
    profile: TripProfileInput,
) -> tuple[int, int, int]:
    """Return (one_way_group_inr, one_way_per_person_inr, round_trip_group_inr)."""
    q = _BUDGET_QUANTILE[profile.budget_tier]
    unit_fare = option.price_min_inr + q * (option.price_max_inr - option.price_min_inr)
    if option.pricing_unit == PricingUnit.PER_VEHICLE:
        vehicles = math.ceil(profile.group_size / 4)
        one_way_group = round(vehicles * unit_fare)
    else:
        one_way_group = round(profile.group_size * unit_fare)
    per_person = round(one_way_group / max(1, profile.group_size))
    round_trip_group = one_way_group * 2
    return one_way_group, per_person, round_trip_group


def _score_budget_fit(
    option: CuratedTransportOption,
    profile: TripProfileInput,
    round_trip_group_inr: int,
) -> tuple[float, str]:
    trip_budget = (
        profile.total_budget_inr
        if profile.total_budget_inr is not None
        else profile.daily_budget_inr * profile.duration_days
    )
    share = round_trip_group_inr / max(1000.0, float(trip_budget))
    affordability = _clamp(1.15 - share, 0.05, 1.0)

    tier_distance = abs(_TIER_ORDINAL[option.budget_tier] - _TIER_ORDINAL[profile.budget_tier])
    tier_score = 1.0 if tier_distance == 0 else (0.60 if tier_distance == 1 else 0.15)
    raw = 0.55 * affordability + 0.45 * tier_score
    tier_note = (
        f"Matches your {profile.budget_tier.value} budget"
        if tier_distance == 0
        else f"{option.budget_tier.value.title()} travel option"
    )
    detail = (
        f"Est. ₹{round_trip_group_inr:,} round-trip for {profile.group_size} "
        f"(~{round(share * 100)}% of ₹{trip_budget:,} trip budget); {tier_note}"
    )
    return _clamp(raw, 0.0, 1.0), detail


def _score_comfort(
    option: CuratedTransportOption,
    profile: TripProfileInput,
) -> tuple[float, str]:
    raw = option.comfort_rating / 5.0
    notes: list[str] = [f"Comfort {option.comfort_rating:.1f}/5"]
    needs_gentle = (
        profile.has_seniors
        or profile.has_kids
        or profile.mobility == MobilityNeed.ACCESSIBLE
    )
    if needs_gentle:
        if option.mode == TransportMode.BUS and option.door_to_door_hours > 8.0:
            raw -= 0.30
            notes.append("Overnight bus can be tiring for seniors or kids")
        if option.sub_mode == TransportSubMode.TRAIN_BUDGET:
            raw -= 0.25
            notes.append("Unreserved/non-AC sleeper may feel uncomfortable")
    return _clamp(raw, 0.05, 1.0), "; ".join(notes)


def _score_duration_efficiency(
    option: CuratedTransportOption,
    fastest_door_hours: float,
    duration_days: int,
) -> tuple[float, str]:
    rel_speed = (fastest_door_hours / option.door_to_door_hours) ** 0.65
    trip_penalty = 1.0 - min(0.65, option.door_to_door_hours / (14.0 * duration_days))
    raw = max(0.05, rel_speed * trip_penalty)
    detail = (
        f"{option.door_to_door_hours:.1f}h door-to-door vs {fastest_door_hours:.1f}h fastest; "
        f"{duration_days}-day trip fit"
    )
    return _clamp(raw, 0.05, 1.0), detail


def _score_season_weather(
    option: CuratedTransportOption,
    profile: TripProfileInput,
) -> tuple[float, str]:
    season_key = profile.season.value
    raw = float(
        option.season_scores.get(season_key, option.season_scores.get("any", 0.8))
    )
    detail = f"{season_key.replace('_', ' ').title()} suitability: {round(raw * 100)}%"
    if option.season_note:
        detail = f"{detail} — {option.season_note}"
    return _clamp(raw, 0.0, 1.0), detail


def _score_safety(
    option: CuratedTransportOption,
    profile: TripProfileInput,
) -> tuple[float, str]:
    raw = option.safety_rating / 5.0
    detail = f"Safety {option.safety_rating:.1f}/5"
    if (
        profile.group_type == TravelGroupType.SOLO
        and option.mode == TransportMode.BUS
        and option.door_to_door_hours > 8.0
    ):
        raw -= 0.10
        detail += " (Overnight highway caution for solo travelers)"
    return _clamp(raw, 0.05, 1.0), detail


def _score_preference(
    option: CuratedTransportOption,
    preferred_mode: PreferredTransportMode,
) -> tuple[float, str]:
    if preferred_mode == PreferredTransportMode.ANY:
        return 1.0, "Open to any transport mode"
    if preferred_mode.value == option.mode.value:
        return 1.0, f"Matches your {option.mode.value} preference"
    return 0.25, f"Differs from your {preferred_mode.value} preference"


def _build_why_this(
    option: CuratedTransportOption,
    factors: list[ScoreFactorContribution],
    one_way_group_inr: int,
    one_way_per_person_inr: int,
    profile: TripProfileInput,
) -> str:
    ranked_factors = sorted(factors, key=lambda f: f.contribution, reverse=True)
    top_two = ranked_factors[:2]
    top_str = " and ".join(f.label.lower() for f in top_two)

    cost_part = (
        f"Est. ₹{one_way_group_inr:,} one-way group"
        if profile.group_size > 1
        else f"Est. ₹{one_way_per_person_inr:,} one-way"
    )
    if profile.group_size > 1:
        cost_part += f" (~₹{one_way_per_person_inr:,}/person)"

    summary = f"Strong on {top_str} — {cost_part}, ~{option.door_to_door_hours:.1f}h door-to-door."
    if option.season_note:
        summary += f" {option.season_note}"
    return summary


def rank_transport_options(
    *,
    catalog: CityTransportCatalog,
    origin: TransportOriginData,
    profile: TripProfileInput,
    preferred_mode: PreferredTransportMode = PreferredTransportMode.ANY,
    weights_override: TransportWeights | None = None,
) -> tuple[list[ScoredTransportOption], TransportWeights]:
    """Score and rank all transport options on the selected origin corridor."""
    weights = weights_override or load_transport_config().weights
    if not origin.options:
        return [], weights

    fastest_door_hours = min(opt.door_to_door_hours for opt in origin.options)
    hub_by_mode: dict[TransportMode, ArrivalHub] = {
        hub.mode: hub for hub in catalog.arrival_hubs
    }

    scored: list[ScoredTransportOption] = []
    for option in origin.options:
        one_way_group, one_way_per_person, round_trip_group = _estimate_group_costs(
            option, profile
        )

        f_budget, d_budget = _score_budget_fit(option, profile, round_trip_group)
        f_comfort, d_comfort = _score_comfort(option, profile)
        f_duration, d_duration = _score_duration_efficiency(
            option, fastest_door_hours, profile.duration_days
        )
        f_season, d_season = _score_season_weather(option, profile)
        f_safety, d_safety = _score_safety(option, profile)
        f_pref, d_pref = _score_preference(option, preferred_mode)

        factor_specs = [
            ("budget_fit", "Budget Fit", f_budget, weights.budget_fit, d_budget),
            ("comfort_score", "Comfort", f_comfort, weights.comfort_score, d_comfort),
            (
                "duration_efficiency",
                "Travel Time Fit",
                f_duration,
                weights.duration_efficiency,
                d_duration,
            ),
            (
                "season_weather_fit",
                "Season & Weather",
                f_season,
                weights.season_weather_fit,
                d_season,
            ),
            ("safety_rating", "Safety", f_safety, weights.safety_rating, d_safety),
            ("preference_match", "Mode Preference", f_pref, weights.preference_match, d_pref),
        ]

        factors: list[ScoreFactorContribution] = []
        raw_total = 0.0
        for key, label, raw_val, weight, detail in factor_specs:
            contrib = 100.0 * weight * raw_val
            raw_total += contrib
            factors.append(
                ScoreFactorContribution(
                    key=key,
                    label=label,
                    raw_score=round(raw_val, 3),
                    weight=weight,
                    contribution=round(contrib, 2),
                    detail=detail,
                )
            )

        why_this = _build_why_this(
            option, factors, one_way_group, one_way_per_person, profile
        )
        scored.append(
            ScoredTransportOption(
                option=option,
                score=round(_clamp(raw_total, 0.0, 100.0), 1),
                estimated_one_way_group_inr=one_way_group,
                estimated_one_way_per_person_inr=one_way_per_person,
                estimated_round_trip_group_inr=round_trip_group,
                is_estimate=True,
                factors=factors,
                why_this=why_this,
                arrival_hub=hub_by_mode.get(option.mode),
            )
        )

    scored.sort(key=lambda item: (-item.score, item.estimated_one_way_group_inr, item.option.option_id))
    return scored, weights
