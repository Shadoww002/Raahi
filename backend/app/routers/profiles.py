"""Traveler profile parsing (NL -> JSON) and owner-scoped persistence endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids
from app.config.settings import Settings
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import assert_owner, get_app_settings, get_db, require_caller
from app.llm.profile_parser import parse_natural_language_profile
from app.models.auth import CallerIdentity
from app.models.profile import (
    NLParseRequest,
    NLParseResponse,
    SavedTripProfile,
    TripProfileInput,
)
from app.services.profile_service import (
    create_profile,
    delete_profile,
    get_profile_with_owner,
    list_profiles,
    update_profile,
)

router = APIRouter(prefix="/api/profiles", tags=["profiles"])

_parse_rate_limit = rate_limit_dependency("parse", "rate_limit_parse_rpm")
_write_rate_limit = rate_limit_dependency("writes", "rate_limit_writes_rpm")


def _ensure_city_exists(city_id: str) -> None:
    if city_id not in list_city_ids():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unsupported city_id {city_id!r}.",
        )


@router.post(
    "/parse",
    response_model=NLParseResponse,
    dependencies=[Depends(_parse_rate_limit)],
)
def parse_profile_text(
    req: NLParseRequest,
    settings: Settings = Depends(get_app_settings),
) -> NLParseResponse:
    """Parse free-form natural language into a validated TripProfileInput."""
    _ensure_city_exists(req.city_id)
    try:
        return parse_natural_language_profile(req.text, city_id=req.city_id, settings=settings)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "",
    response_model=SavedTripProfile,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(_write_rate_limit)],
)
def save_new_profile(
    profile: TripProfileInput,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Validate and save a traveler profile owned by the authenticated caller."""
    _ensure_city_exists(profile.city_id)
    return create_profile(db, profile, owner_id=caller.user_id)


@router.get("", response_model=list[SavedTripProfile])
def get_saved_profiles(
    limit: int = Query(default=20, ge=1, le=100),
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> list[SavedTripProfile]:
    """List saved traveler profiles owned strictly by the authenticated caller."""
    return list_profiles(db, owner_id=caller.user_id, limit=limit)


@router.get("/{profile_id}", response_model=SavedTripProfile)
def get_saved_profile(
    profile_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Fetch a single saved traveler profile owned by caller."""
    found = get_profile_with_owner(db, profile_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    saved, owner_id = found
    assert_owner(owner_id, caller)
    return saved


@router.put(
    "/{profile_id}",
    response_model=SavedTripProfile,
    dependencies=[Depends(_write_rate_limit)],
)
def update_saved_profile(
    profile_id: str,
    profile: TripProfileInput,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Update an existing saved traveler profile owned by caller."""
    _ensure_city_exists(profile.city_id)
    found = get_profile_with_owner(db, profile_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    _, owner_id = found
    assert_owner(owner_id, caller)
    updated = update_profile(db, profile_id, profile)
    if updated is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return updated


@router.delete(
    "/{profile_id}",
    dependencies=[Depends(_write_rate_limit)],
)
def remove_saved_profile(
    profile_id: str,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> dict[str, bool | str]:
    """Delete a saved profile owned by caller."""
    found = get_profile_with_owner(db, profile_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Profile not found.")
    _, owner_id = found
    assert_owner(owner_id, caller)
    delete_profile(db, profile_id)
    return {"deleted": True, "profile_id": profile_id}
