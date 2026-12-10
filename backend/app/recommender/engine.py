"""Single unified weighted recommender for stays, food, attractions, and tips.

No category-specific duplicate scoring pipelines exist: every view filters and
ranks through this same scoring engine with weights loaded from JSON config.
"""

from __future__ import annotations

from app.config.city_loader import CityConfig
from app.config.recommender_config import RecommenderConfig, load_recommender_config
from app.config.settings import Settings
from app.llm.explanation_phrasing import phrase_why_this
from app.models.place import (
    BestTimeOfDay,
    BudgetTier,
    ConfidenceLevel,
    CrowdLevel,
    IndoorOutdoor,
    MobilityAccess,
    Place,
    PlaceCategory,
)
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    SeasonPref,
    StayTierPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
)
from app.models.recommendation import ScoreFactorContribution, ScoredPlace
from app.services.geo import haversine_km

_BUDGET_ORDINAL: dict[BudgetTier, float] = {
    BudgetTier.FREE: 0.5,
    BudgetTier.BUDGET: 1.0,
    BudgetTier.MID: 2.0,
    BudgetTier.LUXURY: 3.0,
    BudgetTier.UNKNOWN: 2.0,
}

_USER_BUDGET_ORDINAL: dict[BudgetTierPref, float] = {
    BudgetTierPref.BUDGET: 1.0,
    BudgetTierPref.MID: 2.0,
    BudgetTierPref.LUXURY: 3.0,
}

_STAY_TIER_ORDINAL: dict[str, float] = {
    "hostel": 1.0,
    "budget": 1.2,
    "mid": 2.0,
    "heritage_haveli": 2.5,
    "luxury": 3.0,
}

_NON_VEG_HINTS = (
    "chicken",
    "mutton",
    "kebab",
    "meat",
    "laal maas",
    "bbq",
    "grill",
    "non-veg",
    "non veg",
    "fish",
    "seafood",
)

_CHAIN_PENALTY_HINTS = (
    "mcdonald",
    "pizza hut",
    "domino",
    "kfc",
    "burger king",
    "starbucks",
    "subway",
    "cafe coffee day",
    "costa coffee",
    "baskin robbins",
    "dunkin",
)


def _score_vibe_match(place: Place, profile: TripProfileInput) -> tuple[float, str]:
    user_vibes = {v.value for v in profile.vibes}
    place_vibes = set(place.vibes)
    overlap = sorted(user_vibes & place_vibes)
    if not overlap:
        if place.category == PlaceCategory.STAY and place.stay_tier == profile.stay_tier.value:
            return 0.50, f"Base stay supporting your {profile.stay_tier.value.replace('_', ' ')} trip"
        return 0.0, "No direct vibe overlap"
    denom = max(1, min(len(user_vibes), max(1, len(place_vibes))))
    raw = 0.5 + 0.5 * (len(overlap) / denom)
    raw = min(1.0, raw)
    vibe_text = ", ".join(v.replace("_", " ") for v in overlap[:3])
    return raw, f"Matches your {vibe_text} vibes"


def _score_budget_fit(place: Place, profile: TripProfileInput) -> tuple[float, str]:
    if place.category == PlaceCategory.STAY and place.stay_tier:
        if (
            place.price_min_inr is not None
            and place.price_min_inr > 1.2 * profile.daily_budget_inr
        ):
            return 0.0, f"Exceeds daily budget (min ₹{place.price_min_inr}/night)"
        p_ord = _STAY_TIER_ORDINAL.get(place.stay_tier, 2.0)
        u_ord = _STAY_TIER_ORDINAL.get(profile.stay_tier.value, 2.0)
        if place.stay_tier == profile.stay_tier.value:
            return 1.0, f"Matches your {place.stay_tier.replace('_', ' ')} stay tier"
        if profile.budget_tier == BudgetTierPref.BUDGET and place.stay_tier == "luxury":
            return 0.05, "Above budget stay tier (luxury)"
        if profile.budget_tier == BudgetTierPref.LUXURY and place.stay_tier == "hostel":
            return 0.10, "Below preferred stay tier (hostel)"
        diff = abs(p_ord - u_ord)
        raw = max(0.05, 1.0 - 0.45 * diff)
        return raw, f"Near your budget ({place.stay_tier.replace('_', ' ')})"

    if place.budget_tier == BudgetTier.FREE:
        raw = {
            BudgetTierPref.BUDGET: 1.0,
            BudgetTierPref.MID: 0.85,
            BudgetTierPref.LUXURY: 0.75,
        }[profile.budget_tier]
        return raw, "Free entry / zero-cost stop"

    if place.budget_tier == BudgetTier.UNKNOWN:
        return 0.50, "Pricing unconfirmed"

    diff = abs(_BUDGET_ORDINAL[place.budget_tier] - _USER_BUDGET_ORDINAL[profile.budget_tier])
    if diff < 0.1:
        return 1.0, f"Fits your {profile.budget_tier.value} budget"
    if diff <= 1.0:
        return 0.55, f"Close to your {profile.budget_tier.value} budget"
    return 0.10, f"Outside your {profile.budget_tier.value} budget"


def _score_group_and_mobility(place: Place, profile: TripProfileInput) -> tuple[float, str]:
    # Group suitability component
    if (
        place.subcategory == "hostel"
        and (profile.group_type == TravelGroupType.FAMILY or profile.has_seniors or profile.has_kids)
    ):
        g_score = 0.05
        g_note = "hostel less suited for family/seniors"
    elif profile.group_type.value in place.suitable_groups:
        g_score = 1.0
        g_note = f"great for {profile.group_type.value}"
    else:
        g_score = 0.20
        g_note = f"less typical for {profile.group_type.value}"

    # Mobility / age accessibility component
    needs_easy = (
        profile.mobility == MobilityNeed.ACCESSIBLE
        or profile.has_seniors
        or profile.has_kids
    )
    if needs_easy:
        m_score = {
            MobilityAccess.EASY: 1.0,
            MobilityAccess.UNKNOWN: 0.55,
            MobilityAccess.MODERATE_STAIRS: 0.25,
            MobilityAccess.STEEP_CLIMB: 0.05,
        }[place.mobility_access]
        m_note = (
            "easy accessible access"
            if place.mobility_access == MobilityAccess.EASY
            else f"{place.mobility_access.value.replace('_', ' ')} caution"
        )
    elif profile.mobility == MobilityNeed.ACTIVE:
        m_score = {
            MobilityAccess.STEEP_CLIMB: 1.0,
            MobilityAccess.MODERATE_STAIRS: 1.0,
            MobilityAccess.EASY: 0.85,
            MobilityAccess.UNKNOWN: 0.70,
        }[place.mobility_access]
        m_note = "suits active exploration"
    else:
        m_score = {
            MobilityAccess.EASY: 1.0,
            MobilityAccess.MODERATE_STAIRS: 0.80,
            MobilityAccess.UNKNOWN: 0.70,
            MobilityAccess.STEEP_CLIMB: 0.50,
        }[place.mobility_access]
        m_note = "comfortable walking access"

    combined = 0.5 * g_score + 0.5 * m_score
    return combined, f"{g_note}; {m_note}".capitalize()


def _has_non_veg_signal(place: Place) -> bool:
    blob = f"{place.name} {place.osm_tags_summary}".lower()
    if "pure veg" in blob or "veg only" in blob:
        return False
    return any(kw in blob for kw in _NON_VEG_HINTS)


def _score_diet_and_style(place: Place, profile: TripProfileInput) -> tuple[float, str]:
    if place.category == PlaceCategory.FOOD:
        tags = set(place.diet_tags)
        has_meat = _has_non_veg_signal(place)
        if profile.diet == DietPreference.JAIN:
            if "jain_friendly" in tags:
                return 1.0, "Jain-friendly dining option"
            if has_meat:
                return 0.0, "Likely non-veg; avoid for Jain preference"
            if "veg" in tags or "sweets" in tags:
                return 0.65, "Vegetarian spot (confirm Jain prep)"
            return 0.35, "Unverified diet compatibility for Jain"
        if profile.diet == DietPreference.VEGAN:
            if "vegan" in tags:
                return 1.0, "Vegan-friendly menu tagged"
            if has_meat:
                return 0.05, "Non-veg focus"
            if "veg" in tags or "cafe" in tags:
                return 0.60, "Veg/cafe option (ask for dairy-free)"
            return 0.40, "Unverified vegan options"
        if profile.diet == DietPreference.VEG:
            if has_meat:
                return 0.05, "Likely non-veg menu"
            if "veg" in tags or "jain_friendly" in tags or "sweets" in tags or "cafe" in tags:
                return 1.0, "Vegetarian-friendly match"
            return 0.55, "General dining (verify veg options)"
        if profile.diet == DietPreference.NON_VEG:
            if has_meat or "rajasthani" in tags or place.subcategory in {"casual_dining", "fine_dining"}:
                return 1.0, "Great match for hearty/non-veg dining"
            return 0.65, "Light vegetarian/cafe stop"
        # DietPreference.ANY
        if "rajasthani" in tags or "street_food" in tags or "sweets" in tags:
            return 1.0, "Popular local dining specialty"
        return 0.80, "Fits open dining preference"

    if place.category == PlaceCategory.STAY:
        if place.stay_tier == profile.stay_tier.value:
            return 1.0, f"Exact match for {place.stay_tier.replace('_', ' ')} stay"
        p_ord = _STAY_TIER_ORDINAL.get(place.stay_tier, 2.0)
        u_ord = _STAY_TIER_ORDINAL.get(profile.stay_tier.value, 2.0)
        if abs(p_ord - u_ord) <= 0.8:
            return 0.60, f"Close alternative to {profile.stay_tier.value.replace('_', ' ')}"
        return 0.15, "Different stay style from preference"

    # Attractions & Tips: pace + season suitability
    pace_score = 0.80
    if profile.pace == TripPace.RELAXED:
        pace_score = (
            0.95
            if (place.estimated_duration_min <= 90 and place.crowd_level != CrowdLevel.HIGH)
            else 0.70
        )
    elif profile.pace == TripPace.PACKED:
        pace_score = 1.0 if place.popularity_rank_score >= 35 else 0.70

    season_score = 0.85
    if profile.season == SeasonPref.SUMMER:
        if place.indoor_outdoor == IndoorOutdoor.INDOOR or place.best_time_of_day in {
            BestTimeOfDay.MORNING,
            BestTimeOfDay.EVENING,
        }:
            season_score = 1.0
        else:
            season_score = 0.55
    elif profile.season == SeasonPref.MONSOON:
        season_score = 0.95 if place.indoor_outdoor != IndoorOutdoor.OUTDOOR else 0.70

    raw = 0.5 * pace_score + 0.5 * season_score
    return raw, f"Suits {profile.pace.value} pace & {profile.season.value.replace('_', ' ')} visits"


def _score_location(
    place: Place,
    anchor_lat: float,
    anchor_lon: float,
    scale_km: float,
    anchor_name: str,
) -> tuple[float, float, str]:
    dist_km = haversine_km(place.lat, place.lon, anchor_lat, anchor_lon)
    raw = 1.0 / (1.0 + (dist_km / scale_km) ** 2)
    return raw, dist_km, f"{dist_km:.1f} km from {anchor_name}"


def _score_prominence(place: Place) -> tuple[float, str]:
    base_prom = place.popularity_rank_score / 100.0
    if getattr(place, "is_chain", False) or any(c in place.name.lower() for c in _CHAIN_PENALTY_HINTS):
        return max(0.05, base_prom * 0.25), "Generic chain outlet (local spots preferred)"
    if getattr(place, "is_must_see", False):
        return min(1.0, max(base_prom, 0.92)), "Must-see signature destination"
    raw = min(1.0, max(0.0, base_prom))
    if place.wikidata_id:
        return raw, "Iconic landmark"
    if "local_favourite" in place.diet_tags:
        return min(1.0, max(raw, 0.72)), "Trusted local dining favourite"
    if place.popularity_rank_score >= 40:
        return raw, "Popular local spot"
    return raw, "Local listing"


def _score_data_trust(place: Place) -> tuple[float, str]:
    if place.verified:
        return 1.0, "Verified details"
    if place.confidence == ConfidenceLevel.HIGH:
        return 0.75, "Listed on OpenStreetMap (unverified)"
    if place.confidence == ConfidenceLevel.MEDIUM:
        return 0.50, "Partial map details (confirm locally)"
    return 0.25, "Limited info — confirm before visiting"


def score_place(
    place: Place,
    profile: TripProfileInput,
    config: RecommenderConfig,
    anchor_lat: float,
    anchor_lon: float,
    anchor_name: str,
    demo_mode: bool = False,
    settings: Settings | None = None,
    allow_llm_phrasing: bool = False,
) -> ScoredPlace:
    """Score a single unified Place against a traveler profile with full factor attribution."""
    w = config.weights

    vibe_raw, vibe_detail = _score_vibe_match(place, profile)
    budget_raw, budget_detail = _score_budget_fit(place, profile)
    group_raw, group_detail = _score_group_and_mobility(place, profile)
    style_raw, style_detail = _score_diet_and_style(place, profile)
    loc_raw, dist_km, loc_detail = _score_location(
        place, anchor_lat, anchor_lon, config.distance_scale_km, anchor_name
    )
    prom_raw, prom_detail = _score_prominence(place)
    trust_raw, trust_detail = _score_data_trust(place)

    specs = [
        ("vibe_match", "Vibe match", vibe_raw, w.vibe_match, vibe_detail),
        ("budget_fit", "Budget fit", budget_raw, w.budget_fit, budget_detail),
        ("group_and_mobility", "Group & mobility", group_raw, w.group_and_mobility, group_detail),
        ("diet_and_style", "Diet & style fit", style_raw, w.diet_and_style, style_detail),
        ("location_proximity", "Location", loc_raw, w.location_proximity, loc_detail),
        ("prominence_richness", "Popularity", prom_raw, w.prominence_richness, prom_detail),
        ("data_trust", "Listing reliability", trust_raw, w.data_trust, trust_detail),
    ]

    factors: list[ScoreFactorContribution] = []
    base_score = 0.0
    for key, label, raw_val, weight, detail in specs:
        contrib = round(100.0 * weight * raw_val, 2)
        base_score += contrib
        factors.append(
            ScoreFactorContribution(
                key=key,
                label=label,
                raw_score=round(raw_val, 4),
                weight=weight,
                contribution=contrib,
                detail=detail,
            )
        )

    base_score = round(min(100.0, base_score), 2)
    penalty = config.demo_unverified_penalty if (demo_mode and not place.verified) else 0.0
    final_score = round(max(0.0, base_score - penalty), 2)

    why_this, explanation_mode = phrase_why_this(
        place=place,
        profile=profile,
        factors=factors,
        distance_km=dist_km,
        demo_mode=demo_mode,
        settings=settings,
        allow_llm=allow_llm_phrasing,
    )

    return ScoredPlace(
        place=place,
        score=final_score,
        base_score=base_score,
        demo_penalty_applied=penalty,
        distance_km=round(dist_km, 2),
        factors=factors,
        why_this=why_this,
        explanation_mode=explanation_mode,
    )


def recommend_places(
    places: list[Place],
    profile: TripProfileInput,
    city_cfg: CityConfig,
    *,
    category: PlaceCategory | None = None,
    anchor_place: Place | None = None,
    diet_filter: DietPreference | None = None,
    budget_filter: BudgetTierPref | None = None,
    stay_tier_filter: StayTierPref | None = None,
    demo_mode: bool = False,
    limit: int = 12,
    config: RecommenderConfig | None = None,
    settings: Settings | None = None,
    allow_llm_phrasing: bool = False,
) -> tuple[list[ScoredPlace], int, str, float, float, RecommenderConfig]:
    """Rank unified Place records across any view using ONE scoring pipeline."""
    cfg = config or load_recommender_config()

    effective_profile = profile
    if diet_filter and diet_filter != profile.diet:
        effective_profile = effective_profile.model_copy(update={"diet": diet_filter})
    if budget_filter and budget_filter != profile.budget_tier:
        effective_profile = effective_profile.model_copy(update={"budget_tier": budget_filter})
    if stay_tier_filter and stay_tier_filter != profile.stay_tier:
        effective_profile = effective_profile.model_copy(update={"stay_tier": stay_tier_filter})

    if anchor_place is not None:
        anchor_lat, anchor_lon = anchor_place.lat, anchor_place.lon
        anchor_name = anchor_place.name
    else:
        anchor_lat, anchor_lon = city_cfg.center.lat, city_cfg.center.lon
        anchor_name = f"{city_cfg.display_name} center"

    candidates = [
        p for p in places if (category is None or p.category == category)
    ]

    # Always honor dietary exclusion from either explicit diet_filter OR traveler profile diet
    effective_diet = diet_filter or effective_profile.diet
    if effective_diet in {DietPreference.VEG, DietPreference.JAIN, DietPreference.VEGAN}:
        filtered_food = [
            p
            for p in candidates
            if p.category != PlaceCategory.FOOD or not _has_non_veg_signal(p)
        ]
        if filtered_food:
            candidates = filtered_food
    if stay_tier_filter is not None and category == PlaceCategory.STAY:
        narrowed = [p for p in candidates if p.stay_tier == stay_tier_filter.value]
        if narrowed:
            candidates = narrowed
    if budget_filter is not None:
        allowed = {
            BudgetTierPref.BUDGET: {BudgetTier.FREE, BudgetTier.BUDGET, BudgetTier.UNKNOWN},
            BudgetTierPref.MID: {BudgetTier.FREE, BudgetTier.BUDGET, BudgetTier.MID, BudgetTier.UNKNOWN},
            BudgetTierPref.LUXURY: {BudgetTier.MID, BudgetTier.LUXURY, BudgetTier.FREE, BudgetTier.UNKNOWN},
        }[budget_filter]
        narrowed = [p for p in candidates if p.budget_tier in allowed]
        if narrowed:
            candidates = narrowed

    # Score fast & deterministically first, then apply optional LLM phrasing strictly on top-N results
    scored = [
        score_place(
            place=p,
            profile=effective_profile,
            config=cfg,
            anchor_lat=anchor_lat,
            anchor_lon=anchor_lon,
            anchor_name=anchor_name,
            demo_mode=demo_mode,
            settings=settings,
            allow_llm_phrasing=False,
        )
        for p in candidates
    ]

    scored.sort(
        key=lambda sp: (
            -sp.score,
            -sp.place.popularity_rank_score,
            sp.distance_km,
            sp.place.name.lower(),
            sp.place.place_id,
        )
    )

    top = scored[:limit]
    if allow_llm_phrasing and settings is not None and settings.llm_configured:
        phrased_top: list[ScoredPlace] = []
        for item in top:
            why_text, mode = phrase_why_this(
                place=item.place,
                profile=effective_profile,
                factors=item.factors,
                distance_km=item.distance_km,
                demo_mode=demo_mode,
                settings=settings,
                allow_llm=True,
            )
            phrased_top.append(item.model_copy(update={"why_this": why_text, "explanation_mode": mode}))
        return phrased_top, len(candidates), anchor_name, anchor_lat, anchor_lon, cfg

    return top, len(candidates), anchor_name, anchor_lat, anchor_lon, cfg
