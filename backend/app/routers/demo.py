"""Demo Mode API endpoint pre-loading a complete sample trip for quick walkthroughs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config.city_loader import list_city_ids
from app.dependencies import get_db
from app.services.demo_service import DemoBootstrapResponse, bootstrap_demo_trip

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.post("/bootstrap", response_model=DemoBootstrapResponse)
def launch_demo_trip(
    city_id: str = Query(default="jaipur"),
    db: Session = Depends(get_db),
) -> DemoBootstrapResponse:
    """Create a complete pre-loaded sample profile, validated plan, and initial expenses."""
    if city_id not in list_city_ids():
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {city_id!r}")
    return bootstrap_demo_trip(db, city_id=city_id)
