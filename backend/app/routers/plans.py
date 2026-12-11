"""Itinerary generation, owner-scoped retrieval, stop swaps, undo, sharing, and replan routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids, load_city_config
from app.core.logging import get_logger
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import (
    assert_owner,
    get_db,
    get_optional_caller,
    require_caller,
)
from app.llm.chat_editor import apply_chat_edit
from app.models.auth import CallerIdentity
from app.models.plan import (
    ChatEditRequest,
    ChatEditResponse,
    GeneratePlanRequest,
    MultiCityCircuitRequest,
    MultiCityCircuitResponse,
    PlanChangeDiff,
    PlanEditRequest,
    PlanMapData,
    ReplanRequest,
    ReplanResponse,
    ShareLinkResponse,
    SwapStopRequest,
    TripPlan,
)
from app.models.profile import TripProfileInput
from app.planner.editor import apply_plan_edit, build_plan_change_diff
from app.planner.engine import generate_itinerary, swap_attraction_in_plan
from app.planner.multi_city import generate_multi_city_circuit
from app.planner.replanner import replan_day_in_plan
from app.services.place_query_service import get_place_from_db, load_places_from_db
from app.services.plan_service import (
    create_or_get_share_token,
    get_latest_plan_for_profile,
    get_plan_by_share_token,
    get_plan_with_owner,
    list_plans_for_owner,
    save_plan,
    undo_saved_plan,
    update_saved_plan,
)
from app.services.profile_service import get_profile_with_owner
from app.services.route_corridor import find_corridor_food_stops

router = APIRouter(prefix="/api/plans", tags=["plans"])
logger = get_logger("routers.plans")

_write_rate_limit = rate_limit_dependency("writes", "rate_limit_writes_rpm")


def _load_owned_plan(db: Session, plan_id: str, caller: CallerIdentity) -> TripPlan:
    found = get_plan_with_owner(db, plan_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Plan not found.")
    plan, owner_id, _ = found
    assert_owner(owner_id, caller)
    return plan


@router.get("", response_model=list[TripPlan])
def list_my_plans(
    limit: int = Query(default=20, ge=1, le=50),
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> list[TripPlan]:
    """List saved itineraries owned strictly by the authenticated caller."""
    return list_plans_for_owner(db, owner_id=caller.user_id, limit=limit)


@router.post(
    "/generate",
    response_model=TripPlan,
    dependencies=[Depends(_write_rate_limit)],
)
def generate_trip_plan(
    req: GeneratePlanRequest,
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Generate a deterministic itinerary; saving or referencing a profile requires caller ownership."""
    if req.city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {req.city_id!r}")

    if req.save and caller is None:
        raise HTTPException(status_code=401, detail="Authentication required to save a trip plan.")

    resolved_profile_id = req.profile_id
    if req.profile_id:
        if caller is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        found_prof = get_profile_with_owner(db, req.profile_id)
        if found_prof is None:
            raise HTTPException(status_code=404, detail="Profile not found.")
        saved_prof, prof_owner = found_prof
        assert_owner(prof_owner, caller)
        profile = (
            req.profile.model_copy(update={"city_id": req.city_id})
            if req.profile is not None
            else TripProfileInput.model_validate(saved_prof.model_dump())
        )
    elif req.profile is not None:
        profile = req.profile.model_copy(update={"city_id": req.city_id})
    else:
        profile = TripProfileInput(city_id=req.city_id)

    city_cfg = load_city_config(req.city_id)
    places = load_places_from_db(db, city_id=req.city_id)
    try:
        plan = generate_itinerary(
            places=places,
            profile=profile,
            city_cfg=city_cfg,
            demo_mode=req.demo_mode,
            use_osrm=req.use_osrm,
        )
    except ValueError as exc:
        logger.warning("Itinerary generation rejected for city=%s: %s", req.city_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if resolved_profile_id:
        plan = plan.model_copy(update={"profile_id": resolved_profile_id})

    if req.save and caller is not None:
        return save_plan(
            db,
            plan,
            profile_id=resolved_profile_id,
            owner_id=caller.user_id,
            is_demo=req.demo_mode,
        )
    return plan


@router.post(
    "/circuit",
    response_model=MultiCityCircuitResponse,
    dependencies=[Depends(_write_rate_limit)],
)
def generate_circuit_plan(
    req: MultiCityCircuitRequest,
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
) -> MultiCityCircuitResponse:
    """Build a multi-city Rajasthan circuit reusing the deterministic city planner and transport links."""
    if req.save_legs and caller is None:
        raise HTTPException(status_code=401, detail="Authentication required to save circuit plans.")
    try:
        return generate_multi_city_circuit(
            db=db,
            req=req,
            owner_id=caller.user_id if caller else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/shared/{share_token}", response_model=TripPlan)
def fetch_shared_plan_readonly(
    share_token: str,
    db: Session = Depends(get_db),
) -> TripPlan:
    """Fetch a read-only sanitized itinerary via an opaque share token."""
    plan = get_plan_by_share_token(db, share_token)
    if plan is None:
        raise HTTPException(status_code=404, detail="Shared itinerary link not found.")
    return plan


@router.get("/by-profile/{profile_id}", response_model=TripPlan)
def fetch_latest_plan_for_profile(
    profile_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Fetch the most recent itinerary saved for a profile owned by caller."""
    found_prof = get_profile_with_owner(db, profile_id)
    if found_prof is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    _, prof_owner = found_prof
    assert_owner(prof_owner, caller)

    plan = get_latest_plan_for_profile(db, profile_id, owner_id=caller.user_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="No saved itinerary found for this profile.")
    return plan


@router.get("/{plan_id}", response_model=TripPlan)
def fetch_plan(
    plan_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Fetch a persisted itinerary owned by caller."""
    return _load_owned_plan(db, plan_id, caller)


@router.post(
    "/{plan_id}/share",
    response_model=ShareLinkResponse,
    dependencies=[Depends(_write_rate_limit)],
)
def create_plan_share_link(
    plan_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> ShareLinkResponse:
    """Generate a read-only share token for an owned plan."""
    _load_owned_plan(db, plan_id, caller)
    token = create_or_get_share_token(db, plan_id)
    if not token:
        raise HTTPException(status_code=404, detail="Plan not found.")
    return ShareLinkResponse(plan_id=plan_id, share_token=token, read_only=True)


@router.post(
    "/{plan_id}/undo",
    response_model=TripPlan,
    dependencies=[Depends(_write_rate_limit)],
)
def undo_plan_edit(
    plan_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Restore the previous snapshot of an owned plan."""
    _load_owned_plan(db, plan_id, caller)
    restored = undo_saved_plan(db, plan_id)
    if restored is None:
        raise HTTPException(status_code=400, detail="No earlier edit snapshot available to undo.")
    return restored


@router.post(
    "/{plan_id}/swap",
    response_model=TripPlan,
    dependencies=[Depends(_write_rate_limit)],
)
def swap_plan_stop(
    plan_id: str,
    req: SwapStopRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Replace an attraction stop in an owned plan and re-validate constraints."""
    existing = _load_owned_plan(db, plan_id, caller)

    new_place = get_place_from_db(db, req.new_place_id)
    if new_place is None:
        raise HTTPException(status_code=404, detail="Replacement place not found.")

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
        logger.warning("Swap rejected on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return update_saved_plan(db, updated)


@router.get("/{plan_id}/map-data", response_model=PlanMapData)
def fetch_plan_map_data(
    plan_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> PlanMapData:
    """Return an owned TripPlan enriched with popular food stops along each day's route."""
    plan = _load_owned_plan(db, plan_id, caller)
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


@router.post(
    "/{plan_id}/replan",
    response_model=ReplanResponse,
    dependencies=[Depends(_write_rate_limit)],
)
def replan_trip_day(
    plan_id: str,
    req: ReplanRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> ReplanResponse:
    """Adapt an owned itinerary day deterministically when closed, rain, or running late."""
    existing = _load_owned_plan(db, plan_id, caller)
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
        logger.warning("Replan rejected on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved_plan = update_saved_plan(db, result.plan)
    return result.model_copy(update={"plan": saved_plan})


@router.post(
    "/{plan_id}/edit-preview",
    response_model=PlanChangeDiff,
    dependencies=[Depends(_write_rate_limit)],
)
def preview_plan_edit(
    plan_id: str,
    req: PlanEditRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> PlanChangeDiff:
    """Validate an edit request and return a non-persisted diff preview before applying."""
    existing = _load_owned_plan(db, plan_id, caller)
    city_cfg = load_city_config(existing.city_id)
    all_places = load_places_from_db(db, existing.city_id)
    try:
        updated = apply_plan_edit(
            plan=existing,
            req=req,
            all_places=all_places,
            city_cfg=city_cfg,
        )
    except ValueError as exc:
        logger.warning("Plan edit preview rejected on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return build_plan_change_diff(existing, updated, edit_request=req, applied=False)


@router.post(
    "/{plan_id}/edit",
    response_model=TripPlan,
    dependencies=[Depends(_write_rate_limit)],
)
def edit_saved_plan(
    plan_id: str,
    req: PlanEditRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> TripPlan:
    """Incrementally add, remove, replace, move, duration-edit, reorder, lock, or adjust an owned plan."""
    existing = _load_owned_plan(db, plan_id, caller)
    city_cfg = load_city_config(existing.city_id)
    all_places = load_places_from_db(db, existing.city_id)
    try:
        updated = apply_plan_edit(
            plan=existing,
            req=req,
            all_places=all_places,
            city_cfg=city_cfg,
        )
    except ValueError as exc:
        logger.warning("Plan edit rejected on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.preview:
        return updated
    return update_saved_plan(db, updated)


@router.post(
    "/{plan_id}/chat-edit",
    response_model=ChatEditResponse,
    dependencies=[Depends(_write_rate_limit)],
)
def chat_edit_saved_plan(
    plan_id: str,
    req: ChatEditRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> ChatEditResponse:
    """Apply (or preview) natural-language edit commands through validated deterministic planner tools."""
    existing = _load_owned_plan(db, plan_id, caller)
    city_cfg = load_city_config(existing.city_id)
    all_places = load_places_from_db(db, existing.city_id)
    try:
        outcome = apply_chat_edit(
            plan=existing,
            message=req.message,
            all_places=all_places,
            city_cfg=city_cfg,
            active_day_number=req.active_day_number,
            preview_only=req.preview_only,
        )
    except ValueError as exc:
        logger.warning("Chat edit rejected on plan=%s: %s", plan_id, exc)
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if req.preview_only:
        return outcome
    saved_plan = update_saved_plan(db, outcome.plan)
    return outcome.model_copy(update={"plan": saved_plan})
