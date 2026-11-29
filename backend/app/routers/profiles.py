"""Traveler profile parsing (NL -> JSON) and SQLite persistence endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids
from app.config.settings import Settings
from app.dependencies import get_app_settings, get_db
from app.llm.profile_parser import parse_natural_language_profile
from app.models.profile import (
    NLParseRequest,
    NLParseResponse,
    SavedTripProfile,
    TripProfileInput,
)
from app.services.profile_service import (
    create_profile,
    get_profile,
    list_profiles,
    update_profile,
)

router = APIRouter(prefix="/api/profiles", tags=["profiles"])


def _ensure_city_exists(city_id: str) -> None:
    if city_id not in list_city_ids():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unsupported city_id {city_id!r}. Available: {list_city_ids()}",
        )


@router.post("/parse", response_model=NLParseResponse)
def parse_profile_text(
    req: NLParseRequest,
    settings: Settings = Depends(get_app_settings),
) -> NLParseResponse:
    """Parse free-form natural language into a validated TripProfileInput."""
    _ensure_city_exists(req.city_id)
    return parse_natural_language_profile(req.text, city_id=req.city_id, settings=settings)


@router.post("", response_model=SavedTripProfile, status_code=status.HTTP_201_CREATED)
def save_new_profile(
    profile: TripProfileInput,
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Validate and save a traveler profile into SQLite."""
    _ensure_city_exists(profile.city_id)
    return create_profile(db, profile)


@router.get("", response_model=list[SavedTripProfile])
def get_saved_profiles(
    limit: int = Query(default=20, ge=1, le=100),
    traveler_email: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[SavedTripProfile]:
    """List recently saved traveler profiles."""
    return list_profiles(db, limit=limit, traveler_email=traveler_email)


@router.get("/{profile_id}", response_model=SavedTripProfile)
def get_saved_profile(
    profile_id: str,
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Fetch a single saved traveler profile."""
    saved = get_profile(db, profile_id)
    if saved is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id!r} not found.")
    return saved


@router.put("/{profile_id}", response_model=SavedTripProfile)
def update_saved_profile(
    profile_id: str,
    profile: TripProfileInput,
    db: Session = Depends(get_db),
) -> SavedTripProfile:
    """Update an existing saved traveler profile."""
    _ensure_city_exists(profile.city_id)
    updated = update_profile(db, profile_id, profile)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Profile {profile_id!r} not found.")
    return updated
