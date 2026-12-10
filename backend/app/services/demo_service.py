"""One-click pre-loaded Demo Mode trip bootstrap service scoped to caller."""

from __future__ import annotations

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config.city_loader import load_city_config
from app.models.budget import BudgetCategory, ExpenseCreateRequest
from app.models.plan import StopRole, TripPlan
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    MobilityNeed,
    ParserMode,
    SavedTripProfile,
    SeasonPref,
    StayTierPref,
    TravelGroupType,
    TripPace,
    TripProfileInput,
    VibeTag,
)
from app.planner.engine import generate_itinerary
from app.services.budget_service import record_expense
from app.services.place_query_service import load_places_from_db
from app.services.plan_service import save_plan
from app.services.profile_service import create_profile


class DemoBootstrapResponse(BaseModel):
    """Pre-loaded sample profile, validated itinerary, and initial expenses for fast demos."""

    city_id: str
    profile: SavedTripProfile
    plan: TripPlan
    expenses_seeded: int
    demo_mode: bool = True
    message: str


def _default_demo_profile(city_id: str, city_display_name: str = "Jaipur") -> TripProfileInput:
    return TripProfileInput(
        city_id=city_id,
        traveler_name=f"Aarav & Family ({city_display_name} Demo)",
        duration_days=3,
        group_type=TravelGroupType.FAMILY,
        group_size=4,
        has_seniors=True,
        has_kids=False,
        budget_tier=BudgetTierPref.MID,
        total_budget_inr=None,
        daily_budget_inr=12000,
        vibes=[VibeTag.HERITAGE, VibeTag.FOOD, VibeTag.SPIRITUAL],
        pace=TripPace.RELAXED,
        mobility=MobilityNeed.ACCESSIBLE,
        diet=DietPreference.VEG,
        stay_tier=StayTierPref.HERITAGE_HAVELI,
        season=SeasonPref.POST_MONSOON,
        source_text=(
            f"3 days family trip with parents in {city_display_name}, "
            "heritage sights, local food and calm temples, relaxed veg stay"
        ),
        parser_mode=ParserMode.MANUAL,
    )


def bootstrap_demo_trip(
    db: Session,
    city_id: str = "jaipur",
    *,
    owner_id: str = "",
) -> DemoBootstrapResponse:
    """Create and persist a deterministic sample trip scoped to `owner_id`."""
    city_cfg = load_city_config(city_id)
    profile_input = _default_demo_profile(city_id, city_cfg.display_name)
    saved_profile = create_profile(db, profile_input, owner_id=owner_id, is_demo=True)

    places = load_places_from_db(db, city_id=city_id)
    raw_plan = generate_itinerary(
        places=places,
        profile=profile_input,
        city_cfg=city_cfg,
        demo_mode=True,
        use_osrm=False,
    )
    saved_plan = save_plan(
        db,
        raw_plan,
        profile_id=saved_profile.profile_id,
        owner_id=owner_id,
        is_demo=True,
    )

    day1 = saved_plan.days[0]
    first_attr = next((s for s in day1.stops if s.role == StopRole.ATTRACTION), None)
    lunch_stop = next((s for s in day1.stops if s.role == StopRole.LUNCH), None)

    sample_expenses = [
        ExpenseCreateRequest(
            plan_id=saved_plan.plan_id,
            day_number=1,
            category=BudgetCategory.STAY,
            title=f"{saved_plan.base_stay.name} (Night 1 Check-in)",
            amount_inr=max(1000, saved_plan.stay_nightly_inr),
            note="Demo sample lodging spend",
        ),
        ExpenseCreateRequest(
            plan_id=saved_plan.plan_id,
            day_number=1,
            category=BudgetCategory.FOOD,
            title=f"Lunch ({lunch_stop.place.name if lunch_stop else city_cfg.default_area})",
            amount_inr=950,
            note="Demo sample veg meal for 4",
        ),
        ExpenseCreateRequest(
            plan_id=saved_plan.plan_id,
            day_number=1,
            category=BudgetCategory.ENTRY,
            title=f"{first_attr.place.name if first_attr else 'Monument'} Family Entry",
            amount_inr=max(200, first_attr.estimated_cost_inr if first_attr else 400),
            note="Demo sample entry fee",
        ),
    ]
    for exp in sample_expenses:
        record_expense(db, exp, saved_plan, owner_id=owner_id)

    return DemoBootstrapResponse(
        city_id=city_id,
        profile=saved_profile,
        plan=saved_plan,
        expenses_seeded=len(sample_expenses),
        demo_mode=True,
        message=f"Loaded 3-day {city_cfg.display_name} Demo Trip ({saved_plan.plan_id}) with verified schedule.",
    )
