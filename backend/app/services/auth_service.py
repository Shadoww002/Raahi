"""Verification helper for Google Identity Services ID tokens."""

from __future__ import annotations

import httpx

from app.models.auth import AuthenticatedTraveler

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"


def verify_google_id_token(
    credential: str,
    *,
    expected_client_id: str = "",
) -> AuthenticatedTraveler:
    """Validate a Google ID token via Google's tokeninfo endpoint."""
    response = httpx.get(
        GOOGLE_TOKENINFO_URL,
        params={"id_token": credential},
        timeout=8.0,
    )
    if response.status_code != 200:
        raise ValueError("Invalid or expired Google sign-in token.")

    payload = response.json()
    aud = str(payload.get("aud", "")).strip()
    if expected_client_id and aud != expected_client_id:
        raise ValueError("Google token client ID does not match this Raahi app.")

    email = str(payload.get("email", "")).strip()
    email_verified = str(payload.get("email_verified", "")).strip().lower() == "true"
    if not email or not email_verified:
        raise ValueError("Google account does not have a verified email address.")

    sub = str(payload.get("sub", "")).strip() or email
    name = str(payload.get("name", "")).strip() or email.split("@")[0]
    picture = str(payload.get("picture", "")).strip()

    return AuthenticatedTraveler(
        sub=sub,
        email=email,
        name=name,
        picture=picture,
        email_verified=True,
        auth_provider="google",
    )
