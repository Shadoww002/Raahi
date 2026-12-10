"""API endpoints for curated intercity transport corridors and transparent ranking."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids, load_city_config
from app.config.transport_config import TransportWeights
from app.dependencies import assert_owner, get_db, get_optional_caller
from app.models.auth import CallerIdentity
from app.models.profile import TripProfileInput
from app.models.transport import (
    PreferredTransportMode,
    TransportOriginsResponse,
    TransportRankRequest,
    TransportRankResponse,
)
from app.services.profile_service import get_profile_with_owner
from app.services.transport_service import (
    find_origin,
    load_transport_catalog,
    rank_transport_options,
    summarize_origins,
)

router = APIRouter(prefix="/api/transport", tags=["transport"])


def _resolve_city_catalog(city_id: str):
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    city_cfg = load_city_config(city_id)
    try:
        return load_transport_catalog(city_cfg)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _execute_transport_rank(
    db: Session,
    caller: CallerIdentity | None,
    *,
    city_id: str,
    origin_id: str,
    profile_id: str | None,
    inline_profile: TripProfileInput | None,
    preferred_mode: PreferredTransportMode,
    weights_override: TransportWeights | None = None,
) -> TransportRankResponse:
    catalog = _resolve_city_catalog(city_id)
    origin = find_origin(catalog, origin_id)
    if origin is None:
        available = ", ".join(o.origin_id for o in catalog.origins)
        raise HTTPException(
            status_code=404,
            detail=f"Unknown origin_id {origin_id!r} for {city_id!r}. Available: {available}",
        )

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

    results, weights_used = rank_transport_options(
        catalog=catalog,
        origin=origin,
        profile=resolved_profile,
        preferred_mode=preferred_mode,
        weights_override=weights_override,
    )

    return TransportRankResponse(
        city_id=city_id,
        origin_id=origin.origin_id,
        origin_name=origin.origin_name,
        distance_km=origin.distance_km,
        preferred_mode=preferred_mode,
        profile_used=resolved_profile,
        weights_used=weights_used,
        arrival_hubs=catalog.arrival_hubs,
        last_curated=catalog.meta.get("last_curated", ""),
        results=results,
    )


@router.get("/origins", response_model=TransportOriginsResponse)
def get_transport_origins(
    city_id: str = Query(default="jaipur"),
) -> TransportOriginsResponse:
    """List curated origin cities and destination arrival hubs."""
    catalog = _resolve_city_catalog(city_id)
    return TransportOriginsResponse(
        city_id=city_id,
        last_curated=catalog.meta.get("last_curated", ""),
        arrival_hubs=catalog.arrival_hubs,
        origins=summarize_origins(catalog),
    )


@router.get("", response_model=TransportRankResponse)
def get_ranked_transport(
    city_id: str = Query(default="jaipur"),
    origin_id: str = Query(default="delhi"),
    profile_id: str | None = Query(default=None),
    preferred_mode: PreferredTransportMode = Query(default=PreferredTransportMode.ANY),
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
) -> TransportRankResponse:
    """Rank transport options using query params (and optional owned profile_id)."""
    return _execute_transport_rank(
        db,
        caller,
        city_id=city_id,
        origin_id=origin_id,
        profile_id=profile_id,
        inline_profile=None,
        preferred_mode=preferred_mode,
    )


@router.post("/rank", response_model=TransportRankResponse)
def post_ranked_transport(
    req: TransportRankRequest,
    caller: CallerIdentity | None = Depends(get_optional_caller),
    db: Session = Depends(get_db),
) -> TransportRankResponse:
    """Rank transport options against an inline or owned traveler profile."""
    return _execute_transport_rank(
        db,
        caller,
        city_id=req.city_id,
        origin_id=req.origin_id,
        profile_id=req.profile_id,
        inline_profile=req.profile,
        preferred_mode=req.preferred_mode,
        weights_override=req.weights_override,
    )
