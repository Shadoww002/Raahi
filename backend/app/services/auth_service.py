"""Authentication, signed session tokens, and Google ID token verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from sqlalchemy.orm import Session

from app.config.settings import Settings
from app.core.logging import get_logger
from app.models.auth import (
    AuthenticatedTraveler,
    AuthSessionResponse,
    CallerIdentity,
    GuestSessionRequest,
)
from app.models.db_models import UserAccountORM

logger = get_logger("auth")

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}

_JWKS_CACHE: dict[str, object] = {"expires_at": 0.0, "keys": {}}


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    pad_len = (-len(data)) % 4
    return base64.urlsafe_b64decode(data + ("=" * pad_len))


def create_session_token(
    identity: CallerIdentity,
    *,
    secret: str,
    ttl_seconds: int = 168 * 3600,
) -> str:
    """Sign a compact HMAC-SHA256 bearer/cookie token for authenticated & guest users."""
    now = int(time.time())
    header = _b64url_encode(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8"))
    payload = _b64url_encode(
        json.dumps(
            {
                "sub": identity.user_id,
                "prov": identity.auth_provider,
                "email": identity.email,
                "name": identity.name,
                "iat": now,
                "exp": now + max(60, ttl_seconds),
            },
            separators=(",", ":"),
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_session_token(token: str, *, secret: str) -> CallerIdentity | None:
    """Verify signature + expiry of a Raahi session token and extract CallerIdentity."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        return None
    header_b64, payload_b64, sig_b64 = parts
    try:
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
        actual_sig = _b64url_decode(sig_b64)
        if not hmac.compare_digest(expected_sig, actual_sig):
            return None

        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        exp = int(payload.get("exp", 0))
        if exp <= int(time.time()):
            return None

        user_id = str(payload.get("sub", "")).strip()
        if not user_id:
            return None
        return CallerIdentity(
            user_id=user_id,
            auth_provider=str(payload.get("prov", "guest")),
            email=str(payload.get("email", "")),
            name=str(payload.get("name", "Guest")),
        )
    except Exception as exc:
        logger.warning("Rejected malformed session token: %s", type(exc).__name__)
        return None


def _get_google_jwks() -> dict[str, dict]:
    now = time.monotonic()
    cached_keys = _JWKS_CACHE.get("keys")
    if isinstance(cached_keys, dict) and cached_keys and float(_JWKS_CACHE.get("expires_at", 0.0)) > now:
        return cached_keys

    resp = httpx.get(GOOGLE_JWKS_URL, timeout=6.0)
    resp.raise_for_status()
    keys_list = resp.json().get("keys", [])
    by_kid = {str(k["kid"]): k for k in keys_list if isinstance(k, dict) and k.get("kid")}
    _JWKS_CACHE["keys"] = by_kid
    _JWKS_CACHE["expires_at"] = now + 3600.0
    return by_kid


def _verify_google_jwt_locally(credential: str, expected_client_id: str) -> AuthenticatedTraveler | None:
    """Verify RS256 Google ID token locally via cached JWKS; return None when not applicable."""
    parts = credential.split(".")
    if len(parts) != 3:
        return None
    try:
        header = json.loads(_b64url_decode(parts[0]).decode("utf-8"))
        if header.get("alg") != "RS256" or not header.get("kid"):
            return None
        jwks = _get_google_jwks()
        jwk = jwks.get(str(header["kid"]))
        if not jwk:
            return None

        n_int = int.from_bytes(_b64url_decode(str(jwk["n"])), "big")
        e_int = int.from_bytes(_b64url_decode(str(jwk["e"])), "big")
        pub_key = rsa.RSAPublicNumbers(e_int, n_int).public_key()

        signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
        pub_key.verify(_b64url_decode(parts[2]), signing_input, padding.PKCS1v15(), hashes.SHA256())

        claims = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    except (InvalidSignature, KeyError, ValueError) as exc:
        raise ValueError("Invalid Google sign-in signature.") from exc
    except Exception as exc:
        logger.info("Local Google JWKS verification skipped (%s); trying tokeninfo.", type(exc).__name__)
        return None

    exp = int(claims.get("exp", 0))
    if exp <= int(time.time()):
        raise ValueError("Google sign-in credential has expired.")
    iss = str(claims.get("iss", "")).strip()
    if iss not in GOOGLE_ISSUERS:
        raise ValueError("Untrusted Google token issuer.")
    aud = str(claims.get("aud", "")).strip()
    if expected_client_id and aud != expected_client_id:
        raise ValueError("Google token client ID does not match this Raahi app.")

    email = str(claims.get("email", "")).strip()
    email_verified = bool(claims.get("email_verified"))
    if not email or not email_verified:
        raise ValueError("Google account does not have a verified email address.")

    sub = str(claims.get("sub", "")).strip() or email
    name = str(claims.get("name", "")).strip() or email.split("@")[0]
    picture = str(claims.get("picture", "")).strip()
    return AuthenticatedTraveler(
        user_id=f"usr_g_{hashlib.sha256(sub.encode('utf-8')).hexdigest()[:16]}",
        sub=sub,
        email=email,
        name=name,
        picture=picture,
        email_verified=True,
        auth_provider="google",
    )


def verify_google_id_token(
    credential: str,
    *,
    expected_client_id: str = "",
) -> AuthenticatedTraveler:
    """Validate a Google ID token locally via JWKS when possible, else Google tokeninfo."""
    local_verified = _verify_google_jwt_locally(credential, expected_client_id)
    if local_verified is not None:
        return local_verified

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
        user_id=f"usr_g_{hashlib.sha256(sub.encode('utf-8')).hexdigest()[:16]}",
        sub=sub,
        email=email,
        name=name,
        picture=picture,
        email_verified=True,
        auth_provider="google",
    )


def _upsert_user_account(db: Session, user: AuthenticatedTraveler) -> None:
    now = datetime.now(timezone.utc)
    row = db.get(UserAccountORM, user.user_id)
    if row is None:
        db.add(
            UserAccountORM(
                user_id=user.user_id,
                auth_provider=user.auth_provider,
                email=user.email or None,
                display_name=user.name or "Guest",
                origin_city=user.origin_city,
                avatar_url=user.picture,
                created_at=now,
                last_seen_at=now,
            )
        )
    else:
        row.display_name = user.name or row.display_name
        if user.origin_city:
            row.origin_city = user.origin_city
        if user.picture:
            row.avatar_url = user.picture
        row.last_seen_at = now
    db.commit()


def issue_guest_session(
    db: Session,
    req: GuestSessionRequest,
    settings: Settings,
) -> AuthSessionResponse:
    """Create a real scoped guest UserAccountORM and signed session token."""
    user_id = f"usr_guest_{uuid.uuid4().hex[:16]}"
    clean_name = (req.name or "Guest").strip() or "Guest"
    clean_origin = (req.origin_city or "").strip()
    user = AuthenticatedTraveler(
        user_id=user_id,
        sub=user_id,
        email="",
        name=clean_name,
        origin_city=clean_origin,
        email_verified=False,
        auth_provider="guest",
    )
    _upsert_user_account(db, user)
    ttl = settings.session_ttl_hours * 3600
    token = create_session_token(
        CallerIdentity(user_id=user.user_id, auth_provider="guest", email="", name=clean_name),
        secret=settings.session_secret,
        ttl_seconds=ttl,
    )
    return AuthSessionResponse(token=token, expires_in_seconds=ttl, user=user)


def issue_google_session(
    db: Session,
    credential: str,
    settings: Settings,
) -> AuthSessionResponse:
    """Verify Google credential, persist account, and issue signed Raahi session."""
    user = verify_google_id_token(credential, expected_client_id=settings.google_client_id)
    _upsert_user_account(db, user)
    ttl = settings.session_ttl_hours * 3600
    token = create_session_token(
        CallerIdentity(
            user_id=user.user_id,
            auth_provider="google",
            email=user.email,
            name=user.name,
        ),
        secret=settings.session_secret,
        ttl_seconds=ttl,
    )
    return AuthSessionResponse(token=token, expires_in_seconds=ttl, user=user)
