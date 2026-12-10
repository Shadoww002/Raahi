"""Itinerary quality evaluation layer beyond hard technical feasibility."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.models.plan import StopRole, TripPlan
from app.models.profile import VibeTag
from app.services.overpass_pipeline import _CHAIN_KEYWORDS

_GENERIC_SHOP_NOISE = (
    "big bazar",
    "smart bazaar",
    "varun bazar",
    "general store",
    "metal staircase",
    "pvt. ltd",
    "farmers market",
    "vegetable market",
)


@dataclass
class QualityEvaluationResult:
    """Domain-level evaluation of itinerary relevance, landmark coverage, and meal realism."""

    passed: bool
    score: int
    checks_passed: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)


def evaluate_itinerary_quality(plan: TripPlan) -> QualityEvaluationResult:
    """Evaluate experiential quality beyond hard constraint validation."""
    issues: list[str] = []
    checks_passed: list[str] = []
    score = 100

    all_stops = [s for d in plan.days for s in d.stops]
    attrs = [s for s in all_stops if s.role == StopRole.ATTRACTION]
    meals = [s for s in all_stops if s.role in {StopRole.LUNCH, StopRole.DINNER}]

    # 1. Zero noisy businesses or QSR fast-food chains
    bad_noise = [
        s.place.name
        for s in all_stops
        if any(pat in s.place.name.lower() for pat in (*_GENERIC_SHOP_NOISE, *_CHAIN_KEYWORDS))
    ]
    if bad_noise:
        issues.append(f"Non-authentic chain or retail noise present: {bad_noise}")
        score -= 25
    else:
        checks_passed.append("no_noise_or_chains")

    # 2. Must-see coverage for heritage/sightseeing itineraries
    must_see_count = sum(1 for s in attrs if getattr(s.place, "is_must_see", False))
    if VibeTag.HERITAGE in plan.profile_used.vibes or VibeTag.SPIRITUAL in plan.profile_used.vibes:
        if must_see_count >= min(2, max(1, len(plan.days))):
            checks_passed.append("must_see_coverage")
        else:
            issues.append(
                f"Low must-see coverage ({must_see_count}) for heritage/spiritual profile."
            )
            score -= 20
    else:
        checks_passed.append("must_see_coverage")

    # 3. Dinner timing realism (>= 18:30 / 1110 min) and non-snack dinner
    early_dinners = [
        f"Day {d.day_number}: {s.place.name} ({s.arrival_time})"
        for d in plan.days
        for s in d.stops
        if s.role == StopRole.DINNER and s.arrival_min < 1110
    ]
    snack_dinners = [
        s.place.name for s in meals if s.role == StopRole.DINNER and s.place.subcategory == "sweets_snacks"
    ]
    if early_dinners:
        issues.append(f"Unrealistic early dinner timing: {early_dinners}")
        score -= 15
    elif snack_dinners:
        issues.append(f"Sweet/snack stall scheduled for full dinner: {snack_dinners}")
        score -= 10
    else:
        checks_passed.append("realistic_dinner_slots")

    # 4. Balanced experience diversity (at least 1 non-empty attraction per day when budget permits)
    empty_days = [d.day_number for d in plan.days if d.attractions_count == 0]
    if empty_days and plan.profile_used.daily_budget_inr >= 2500:
        issues.append(f"Empty sightseeing day(s) {empty_days} despite adequate budget.")
        score -= 15
    else:
        checks_passed.append("balanced_days")

    return QualityEvaluationResult(
        passed=len(issues) == 0,
        score=max(0, score),
        checks_passed=checks_passed,
        issues=issues,
    )
