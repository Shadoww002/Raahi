"""FastAPI dependency helpers backed by app.state."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Request
from sqlalchemy.orm import Session

from app.config.settings import Settings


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
