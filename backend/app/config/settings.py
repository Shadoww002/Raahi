"""Environment-driven application settings (works out-of-the-box with zero .env keys)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from app.config.city_loader import get_repo_root
from app.core.logging import get_logger

logger = get_logger("settings")


def _load_dotenv_if_present(repo_root: Path) -> None:
    """Lightweight .env loader (avoids extra dependency; never overwrites real env vars)."""
    env_path = repo_root / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def normalize_database_url(raw_url: str) -> str:
    """Normalize Render/Supabase/Neon postgres:// URLs for SQLAlchemy + psycopg."""
    cleaned = raw_url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgres://")
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned.removeprefix("postgresql://")
    return cleaned


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Raahi backend."""

    app_name: str = "Raahi"
    tagline: str = "Welcome. Your trip, sorted."
    environment: str = "development"
    default_city: str = "jaipur"
    database_url: str = ""
    session_secret: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    session_ttl_hours: int = 168
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    allow_llm_phrasing: bool = False
    google_client_id: str = ""
    enable_demo_mode: bool = True
    rate_limit_enabled: bool = True
    rate_limit_auth_rpm: int = 30
    rate_limit_writes_rpm: int = 45
    rate_limit_parse_rpm: int = 25
    rate_limit_demo_rpm: int = 12
    cors_origins: list[str] = field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    cors_origin_regex: str = r"^https://raahi(-[a-z0-9-]+)?\.vercel\.app$"

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def llm_configured(self) -> bool:
        return bool(self.llm_api_key.strip())

    @property
    def google_auth_configured(self) -> bool:
        return bool(self.google_client_id.strip())


def get_settings(repo_root: Path | None = None) -> Settings:
    """Load runtime settings from environment variables and optional .env file."""
    root = repo_root or get_repo_root()
    _load_dotenv_if_present(root)

    env_name = os.getenv("RAAHI_ENV", "development").strip() or "development"
    default_db = f"sqlite:///{(root / 'data' / 'raahi.db').as_posix()}"
    raw_db = os.getenv("RAAHI_DB_URL", "").strip() or default_db
    db_url = normalize_database_url(raw_db)

    cors_raw = os.getenv(
        "RAAHI_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    cors_origins = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]
    cors_origin_regex = os.getenv(
        "RAAHI_CORS_ORIGIN_REGEX",
        r"^https://raahi(-[a-z0-9-]+)?\.vercel\.app$",
    ).strip()

    session_secret = os.getenv("RAAHI_SESSION_SECRET", "").strip()
    if not session_secret:
        session_secret = secrets.token_urlsafe(32)
        if env_name.lower() == "production":
            logger.warning(
                "RAAHI_SESSION_SECRET is not set in production; sessions reset on restart."
            )

    if env_name.lower() == "production" and db_url.startswith("sqlite:///"):
        logger.warning(
            "Production is configured with local SQLite (%s); use PostgreSQL RAAHI_DB_URL for persistent storage.",
            db_url,
        )

    llm_key = os.getenv("RAAHI_LLM_API_KEY", "").strip()
    return Settings(
        environment=env_name,
        default_city=os.getenv("RAAHI_DEFAULT_CITY", "jaipur").strip() or "jaipur",
        database_url=db_url,
        session_secret=session_secret,
        session_ttl_hours=int(os.getenv("RAAHI_SESSION_TTL_HOURS", "168")),
        llm_api_key=llm_key,
        llm_base_url=(
            os.getenv("RAAHI_LLM_BASE_URL", "https://api.openai.com/v1").strip()
            or "https://api.openai.com/v1"
        ),
        llm_model=os.getenv("RAAHI_LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        allow_llm_phrasing=_parse_bool(os.getenv("RAAHI_ALLOW_LLM_PHRASING"), bool(llm_key)),
        google_client_id=(
            os.getenv("RAAHI_GOOGLE_CLIENT_ID")
            or os.getenv("GOOGLE_CLIENT_ID")
            or os.getenv("NEXT_PUBLIC_GOOGLE_CLIENT_ID")
            or ""
        ).strip(),
        enable_demo_mode=_parse_bool(os.getenv("RAAHI_ENABLE_DEMO_MODE"), True),
        rate_limit_enabled=_parse_bool(os.getenv("RAAHI_RATE_LIMIT_ENABLED"), True),
        rate_limit_auth_rpm=int(os.getenv("RAAHI_RATE_LIMIT_AUTH_RPM", "30")),
        rate_limit_writes_rpm=int(os.getenv("RAAHI_RATE_LIMIT_WRITES_RPM", "45")),
        rate_limit_parse_rpm=int(os.getenv("RAAHI_RATE_LIMIT_PARSE_RPM", "25")),
        rate_limit_demo_rpm=int(os.getenv("RAAHI_RATE_LIMIT_DEMO_RPM", "12")),
        cors_origins=cors_origins,
        cors_origin_regex=cors_origin_regex,
    )
