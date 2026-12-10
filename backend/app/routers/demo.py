"""Demo Mode API endpoint pre-loading a caller-scoped sample trip."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids
from app.config.settings import Settings
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import get_app_settings, get_db, require_caller
from app.models.auth import CallerIdentity
from app.services.demo_service import DemoBootstrapResponse, bootstrap_demo_trip

router = APIRouter(prefix="/api/demo", tags=["demo"])

_demo_rate_limit = rate_limit_dependency("demo", "rate_limit_demo_rpm")


@router.post(
    "/bootstrap",
    response_model=DemoBootstrapResponse,
    dependencies=[Depends(_demo_rate_limit)],
)
def launch_demo_trip(
    city_id: str = Query(default="jaipur"),
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
) -> DemoBootstrapResponse:
    """Create a complete sample profile, validated plan, and initial expenses owned by caller."""
    if not settings.enable_demo_mode:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo bootstrap is disabled in this environment.",
        )
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    return bootstrap_demo_trip(db, city_id=city_id, owner_id=caller.user_id)
