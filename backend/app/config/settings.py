"""Environment-driven application settings (works out-of-the-box with zero .env keys)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from app.config.city_loader import get_repo_root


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


@dataclass(frozen=True)
class Settings:
    """Runtime settings for Raahi backend."""

    app_name: str = "Raahi"
    tagline: str = "Welcome. Your trip, sorted."
    default_city: str = "jaipur"
    database_url: str = ""
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    google_client_id: str = ""
    cors_origins: list[str] = field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    cors_origin_regex: str = r"https://.*\.vercel\.app"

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

    default_db = f"sqlite:///{(root / 'data' / 'raahi.db').as_posix()}"
    cors_raw = os.getenv(
        "RAAHI_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    cors_origins = [origin.strip() for origin in cors_raw.split(",") if origin.strip()]
    cors_origin_regex = os.getenv(
        "RAAHI_CORS_ORIGIN_REGEX",
        r"https://.*\.vercel\.app",
    ).strip()

    return Settings(
        default_city=os.getenv("RAAHI_DEFAULT_CITY", "jaipur").strip() or "jaipur",
        database_url=os.getenv("RAAHI_DB_URL", default_db).strip() or default_db,
        llm_api_key=os.getenv("RAAHI_LLM_API_KEY", "").strip(),
        llm_base_url=(
            os.getenv("RAAHI_LLM_BASE_URL", "https://api.openai.com/v1").strip()
            or "https://api.openai.com/v1"
        ),
        llm_model=os.getenv("RAAHI_LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini",
        google_client_id=(
            os.getenv("RAAHI_GOOGLE_CLIENT_ID")
            or os.getenv("GOOGLE_CLIENT_ID")
            or os.getenv("NEXT_PUBLIC_GOOGLE_CLIENT_ID")
            or ""
        ).strip(),
        cors_origins=cors_origins,
        cors_origin_regex=cors_origin_regex,
    )
