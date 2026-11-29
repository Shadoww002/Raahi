"""Pydantic schemas for Google Identity Services authentication."""

from __future__ import annotations

from pydantic import BaseModel, Field


class GoogleAuthConfigResponse(BaseModel):
    """Public configuration indicating whether live Google Sign-In is enabled."""

    enabled: bool
    client_id: str = ""


class GoogleVerifyRequest(BaseModel):
    """Google ID token credential returned by Google Identity Services."""

    credential: str = Field(..., min_length=10, max_length=8192)


class AuthenticatedTraveler(BaseModel):
    """Verified traveler identity returned after checking Google ID token."""

    sub: str
    email: str
    name: str
    picture: str = ""
    email_verified: bool = True
    auth_provider: str = "google"
