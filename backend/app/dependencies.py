"""FastAPI dependency helpers for settings, DB sessions, and caller ownership enforcement."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config.settings import Settings
from app.models.auth import CallerIdentity
from app.services.auth_service import decode_session_token

SESSION_COOKIE_NAME = "raahi_session"


def get_app_settings(request: Request) -> Settings:
    """Return runtime Settings stored on FastAPI app.state."""
    return request.app.state.settings


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy Session from app.state.session_factory."""
    db: Session = request.app.state.session_factory()
    try:
        yield db
    finally:
        db.close()


def get_optional_caller(
    request: Request,
    settings: Settings = Depends(get_app_settings),
) -> CallerIdentity | None:
    """Extract and verify caller identity from Bearer token or HttpOnly session cookie."""
    auth_header = request.headers.get("authorization", "").strip()
    token = ""
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    if not token:
        token = request.cookies.get(SESSION_COOKIE_NAME, "").strip()
    if not token:
        return None
    return decode_session_token(token, secret=settings.session_secret)


def require_caller(
    caller: CallerIdentity | None = Depends(get_optional_caller),
) -> CallerIdentity:
    """Require a valid signed session (Google or scoped Guest)."""
    if caller is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return caller


def assert_owner(owner_id: str, caller: CallerIdentity) -> None:
    """Ensure the authenticated caller owns the target profile, plan, or expense."""
    if not owner_id or owner_id != caller.user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this resource.",
        )
