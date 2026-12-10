"""Authentication config, guest sessions, and Google Sign-In verification endpoints."""

from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config.settings import Settings
from app.core.logging import get_logger
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import SESSION_COOKIE_NAME, get_app_settings, get_db, require_caller
from app.models.auth import (
    AuthSessionResponse,
    CallerIdentity,
    GoogleAuthConfigResponse,
    GoogleVerifyRequest,
    GuestSessionRequest,
)
from app.services.auth_service import issue_google_session, issue_guest_session

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = get_logger("routers.auth")

_auth_rate_limit = rate_limit_dependency("auth", "rate_limit_auth_rpm")


def _set_session_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
        path="/",
    )


@router.get("/config", response_model=GoogleAuthConfigResponse)
def get_auth_config(
    settings: Settings = Depends(get_app_settings),
) -> GoogleAuthConfigResponse:
    """Expose public Google OAuth Client ID if configured."""
    return GoogleAuthConfigResponse(
        enabled=settings.google_auth_configured,
        client_id=settings.google_client_id,
    )


@router.post(
    "/guest",
    response_model=AuthSessionResponse,
    dependencies=[Depends(_auth_rate_limit)],
)
def start_guest_session(
    req: GuestSessionRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AuthSessionResponse:
    """Issue a scoped signed session for a guest traveller without friction."""
    session_res = issue_guest_session(db, req, settings)
    _set_session_cookie(response, session_res.token, settings)
    return session_res


@router.post(
    "/google",
    response_model=AuthSessionResponse,
    dependencies=[Depends(_auth_rate_limit)],
)
def verify_google_sign_in(
    req: GoogleVerifyRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> AuthSessionResponse:
    """Verify a Google ID token, store account, and issue a signed Raahi session."""
    try:
        session_res = issue_google_session(db, req.credential, settings)
        _set_session_cookie(response, session_res.token, settings)
        return session_res
    except ValueError as exc:
        logger.warning("Google sign-in rejected: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Google sign-in verification failed.",
        ) from exc
    except httpx.HTTPError as exc:
        logger.warning("Google verification service unreachable: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not reach Google verification service. Try guest mode or retry.",
        ) from exc


@router.get("/me", response_model=CallerIdentity)
def read_current_caller(caller: CallerIdentity = Depends(require_caller)) -> CallerIdentity:
    """Return the authenticated caller's server-verified identity."""
    return caller


@router.post("/logout")
def logout_session(response: Response, settings: Settings = Depends(get_app_settings)) -> dict[str, bool]:
    """Clear the HttpOnly session cookie."""
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        samesite="none" if settings.is_production else "lax",
        secure=settings.is_production,
    )
    return {"logged_out": True}
