"""Unified recommendation endpoints across stay, food, attraction, and tip views."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids, load_city_config
from app.config.settings import Settings
from app.dependencies import assert_owner, get_app_settings, get_db, get_optional_caller
from app.models.auth import CallerIdentity
from app.models.place import Place, PlaceCategory
from app.models.profile import (
    BudgetTierPref,
    DietPreference,
    StayTierPref,
    TripProfileInput,
)
from app.models.recommendation import RecommendationRequest, RecommendationResponse
from app.recommender.engine import recommend_places
from app.services.place_query_service import (
    get_place_from_db,
    list_anchor_places,
    load_places_from_db,
)
from app.services.profile_service import get_profile_with_owner

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _run_recommendation(
    db: Session,
    settings: Settings,
    caller: CallerIdentity | None,
    *,
    city_id: str,
    profile_id: str | None,
    inline_profile: TripProfileInput | None,
    category: PlaceCategory | None,
    anchor_place_id: str | None,
    diet_filter: DietPreference | None,
    budget_filter: BudgetTierPref | None,
    stay_tier_filter: StayTierPref | None,
    demo_mode: bool,
    limit: int,
) -> RecommendationResponse:
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")

    city_cfg = load_city_config(city_id)

    resolved_profile: TripProfileInput
    if inline_profile is not None:
        resolved_profile = inline_profile.model_copy(update={"city_id": city_id})
    elif profile_id:
        if caller is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        found = get_profile_with_owner(db, profile_id)
        if found is None:
            raise HTTPException(status_code=404, detail="Profile not found.")
        saved, owner_id = found
        assert_owner(owner_id, caller)
        resolved_profile = TripProfileInput.model_validate(saved.model_dump())
    else:
        resolved_profile = TripProfileInput(city_id=city_id)

    anchor_place: Place | None = None
    if anchor_place_id:
        anchor_place = get_place_from_db(db, anchor_place_id)
        if anchor_place is None:
            raise HTTPException(status_code=404, detail="Anchor place not found.")

    places = load_places_from_db(db, city_id=city_id, category=category)
    results, total_candidates, anchor_name, anchor_lat, anchor_lon, cfg = recommend_places(
        places=places,
        profile=resolved_profile,
        city_cfg=city_cfg,
        category=category,
        anchor_place=anchor_place,
        diet_filter=diet_filter,
        budget_filter=budget_filter,
        stay_tier_filter=stay_tier_filter,
        demo_mode=demo_mode,
        limit=limit,
        settings=settings,
        allow_llm_phrasing=settings.allow_llm_phrasing,
    )

    return RecommendationResponse(
        city_id=city_id,
        category=category,
        demo_mode=demo_mode,
        anchor_name=anchor_name,
        anchor_lat=anchor_lat,
        anchor_lon=anchor_lon,
        weights_used=cfg.weights,
        profile_used=resolved_profile,
        total_candidates=total_candidates,
        results=results,
    )


@router.get("/anchors", response_model=list[Place])
def get_anchor_stops(
    city_id: str = Query(default="jaipur"),
    limit: int = Query(default=10, ge=1, le=20),
    db: Session = Depends(get_db),
) -> list[Place]:
    """Return top notable landmarks usable as 'Near Stop' spatial anchors."""
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    return list_anchor_places(db, city_id=city_id, limit=limit)


@router.get("", response_model=RecommendationResponse)
def get_recommendations(
    city_id: str = Query(default="jaipur"),
    profile_id: str | None = Query(default=None),
    category: PlaceCategory | None = Query(default=None),
    anchor_place_id: str | None = Query(default=None),
    diet_filter: DietPreference | None = Query(default=None),
    budget_filter: BudgetTierPref | None = Query(default=None),
    stay_tier_filter: StayTierPref | None = Query(default=None),
    demo_mode: bool = Query(default=False),
    limit: int = Query(default=12, ge=1, le=50),
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> RecommendationResponse:
    """Rank places across stay, food, attraction, or tip views via ONE recommender."""
    return _run_recommendation(
        db,
        settings,
        caller,
        city_id=city_id,
        profile_id=profile_id,
        inline_profile=None,
        category=category,
        anchor_place_id=anchor_place_id,
        diet_filter=diet_filter,
        budget_filter=budget_filter,
        stay_tier_filter=stay_tier_filter,
        demo_mode=demo_mode,
        limit=limit,
    )


@router.post("", response_model=RecommendationResponse)
def post_recommendations(
    req: RecommendationRequest,
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> RecommendationResponse:
    """Rank places against an inline or saved profile using ONE recommender."""
    return _run_recommendation(
        db,
        settings,
        caller,
        city_id=req.city_id,
        profile_id=req.profile_id,
        inline_profile=req.profile,
        category=req.category,
        anchor_place_id=req.anchor_place_id,
        diet_filter=req.diet_filter,
        budget_filter=req.budget_filter,
        stay_tier_filter=req.stay_tier_filter,
        demo_mode=req.demo_mode,
        limit=req.limit,
    )
