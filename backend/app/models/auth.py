"""Pydantic schemas for sessions, guest identity, and Google Sign-In."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GoogleAuthConfigResponse(BaseModel):
    """Public configuration indicating whether live Google Sign-In is enabled."""

    enabled: bool
    client_id: str = ""


class GoogleVerifyRequest(BaseModel):
    """Google ID token credential returned by Google Identity Services."""

    credential: str = Field(..., min_length=10, max_length=8192)


class GuestSessionRequest(BaseModel):
    """Request to start or refresh an isolated guest traveler session."""

    name: str = Field(default="Guest", max_length=80)
    origin_city: str = Field(default="", max_length=80)


class AuthenticatedTraveler(BaseModel):
    """Verified traveler identity returned by backend authentication."""

    user_id: str
    sub: str
    email: str = ""
    name: str
    picture: str = ""
    origin_city: str = ""
    email_verified: bool = False
    auth_provider: str = "guest"


class AuthSessionResponse(BaseModel):
    """Issued backend session including signed bearer token and user info."""

    token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: AuthenticatedTraveler


class CallerIdentity(BaseModel):
    """Resolved request identity injected into protected route handlers."""

    user_id: str
    auth_provider: str
    email: str = ""
    name: str = "Guest"
