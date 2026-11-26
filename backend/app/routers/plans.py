"""Itinerary generation, retrieval, and stop-swap API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids, load_city_config
from app.dependencies import get_db
from app.models.plan import (
    GeneratePlanRequest,
    PlanMapData,
    ReplanRequest,
    ReplanResponse,
    SwapStopRequest,
    TripPlan,
)
from app.models.profile import TripProfileInput
from app.planner.engine import generate_itinerary, swap_attraction_in_plan
from app.planner.replanner import replan_day_in_plan
from app.services.place_query_service import get_place_from_db, load_places_from_db
from app.services.plan_service import (
    get_latest_plan_for_profile,
    get_plan,
    save_plan,
    update_saved_plan,
)
from app.services.profile_service import get_profile
from app.services.route_corridor import find_corridor_food_stops

router = APIRouter(prefix="/api/plans", tags=["plans"])


@router.post("/generate", response_model=TripPlan)
def generate_trip_plan(
    req: GeneratePlanRequest,
    db: Session = Depends(get_db),
) -> TripPlan:
    """Generate a deterministic, validated day-by-day itinerary."""
    if req.city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {req.city_id!r}")

    city_cfg = load_city_config(req.city_id)

    resolved_profile_id = req.profile_id
    if req.profile is not None:
        profile = req.profile.model_copy(update={"city_id": req.city_id})
    elif req.profile_id:
        saved = get_profile(db, req.profile_id)
        if saved is None:
            raise HTTPException(
                status_code=404, detail=f"Profile {req.profile_id!r} not found."
            )
        profile = TripProfileInput.model_validate(saved.model_dump())
    else:
        profile = TripProfileInput(city_id=req.city_id)

    places = load_places_from_db(db, city_id=req.city_id)
    plan = generate_itinerary(
        places=places,
        profile=profile,
        city_cfg=city_cfg,
        demo_mode=req.demo_mode,
        use_osrm=req.use_osrm,
    )
    if resolved_profile_id:
        plan = plan.model_copy(update={"profile_id": resolved_profile_id})

    if req.save:
        return save_plan(db, plan, profile_id=resolved_profile_id)
    return plan


@router.get("/by-profile/{profile_id}", response_model=TripPlan)
def fetch_latest_plan_for_profile(
    profile_id: str,
    db: Session = Depends(get_db),
) -> TripPlan:
    """Fetch the most recent itinerary saved for a traveler profile."""
    plan = get_latest_plan_for_profile(db, profile_id)
    if plan is None:
        raise HTTPException(
            status_code=404, detail=f"No saved itinerary found for profile {profile_id!r}."
        )
    return plan


@router.get("/{plan_id}", response_model=TripPlan)
def fetch_plan(plan_id: str, db: Session = Depends(get_db)) -> TripPlan:
    """Fetch a persisted itinerary by plan_id."""
    plan = get_plan(db, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id!r} not found.")
    return plan


@router.post("/{plan_id}/swap", response_model=TripPlan)
def swap_plan_stop(
    plan_id: str,
    req: SwapStopRequest,
    db: Session = Depends(get_db),
) -> TripPlan:
    """Replace an attraction stop in a saved plan and re-validate constraints."""
    existing = get_plan(db, plan_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id!r} not found.")

    new_place = get_place_from_db(db, req.new_place_id)
    if new_place is None:
        raise HTTPException(
            status_code=404, detail=f"Replacement place {req.new_place_id!r} not found."
        )

    city_cfg = load_city_config(existing.city_id)
    all_places = load_places_from_db(db, existing.city_id)
    try:
        updated = swap_attraction_in_plan(
            plan=existing,
            day_number=req.day_number,
            old_place_id=req.old_place_id,
            new_place=new_place,
            all_places=all_places,
            city_cfg=city_cfg,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return update_saved_plan(db, updated)


@router.get("/{plan_id}/map-data", response_model=PlanMapData)
def fetch_plan_map_data(plan_id: str, db: Session = Depends(get_db)) -> PlanMapData:
    """Return a saved TripPlan enriched with popular food stops along each day's route."""
    plan = get_plan(db, plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id!r} not found.")

    city_cfg = load_city_config(plan.city_id)
    all_places = load_places_from_db(db, plan.city_id)
    corridor_by_day = {
        day.day_number: find_corridor_food_stops(
            day=day,
            all_places=all_places,
            profile=plan.profile_used,
            city_cfg=city_cfg,
        )
        for day in plan.days
    }
    return PlanMapData(plan=plan, corridor_food_by_day=corridor_by_day)


@router.post("/{plan_id}/replan", response_model=ReplanResponse)
def replan_trip_day(
    plan_id: str,
    req: ReplanRequest,
    db: Session = Depends(get_db),
) -> ReplanResponse:
    """Adapt an itinerary day deterministically when a place closes, it rains, or traveler runs late."""
    existing = get_plan(db, plan_id)
    if existing is None:
        raise HTTPException(status_code=404, detail=f"Plan {plan_id!r} not found.")

    city_cfg = load_city_config(existing.city_id)
    all_places = load_places_from_db(db, existing.city_id)
    try:
        result = replan_day_in_plan(
            plan=existing,
            req=req,
            all_places=all_places,
            city_cfg=city_cfg,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_plan = update_saved_plan(db, result.plan)
    return result.model_copy(update={"plan": saved_plan})
