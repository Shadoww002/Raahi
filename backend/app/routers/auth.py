"""Authentication config & Google Sign-In verification endpoints."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, status

from app.config.settings import Settings
from app.dependencies import get_app_settings
from app.models.auth import (
    AuthenticatedTraveler,
    GoogleAuthConfigResponse,
    GoogleVerifyRequest,
)
from app.services.auth_service import verify_google_id_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/config", response_model=GoogleAuthConfigResponse)
def get_auth_config(
    settings: Settings = Depends(get_app_settings),
) -> GoogleAuthConfigResponse:
    """Expose public Google OAuth Client ID if configured."""
    return GoogleAuthConfigResponse(
        enabled=settings.google_auth_configured,
        client_id=settings.google_client_id,
    )


@router.post("/google", response_model=AuthenticatedTraveler)
def verify_google_sign_in(
    req: GoogleVerifyRequest,
    settings: Settings = Depends(get_app_settings),
) -> AuthenticatedTraveler:
    """Verify a Google Identity Services ID token and return verified traveler info."""
    try:
        return verify_google_id_token(
            req.credential,
            expected_client_id=settings.google_client_id,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not reach Google verification service. Try again or continue as guest.",
        ) from exc
