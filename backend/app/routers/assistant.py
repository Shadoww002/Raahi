"""Owner-scoped In-Trip AI Travel Assistant endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config.city_loader import load_city_config
from app.core.rate_limit import rate_limit_dependency
from app.dependencies import assert_owner, get_db, require_caller
from app.llm.travel_assistant import answer_travel_query
from app.models.assistant import AssistantQueryRequest, AssistantQueryResponse
from app.models.auth import CallerIdentity
from app.services.budget_service import build_budget_summary
from app.services.place_query_service import load_places_from_db
from app.services.plan_service import get_plan_with_owner
from app.services.safety_service import load_city_safety

router = APIRouter(prefix="/api/assistant", tags=["assistant"])
_parse_rate_limit = rate_limit_dependency("assistant", "rate_limit_parse_rpm")


@router.post(
    "/query",
    response_model=AssistantQueryResponse,
    dependencies=[Depends(_parse_rate_limit)],
)
def query_travel_assistant(
    req: AssistantQueryRequest,
    caller: CallerIdentity = Depends(require_caller),
    db: Session = Depends(get_db),
) -> AssistantQueryResponse:
    """Answer an in-trip question using strictly the owner's trip context & city catalog."""
    plan = None
    budget = None
    effective_city = req.city_id
    if req.plan_id:
        found = get_plan_with_owner(db, req.plan_id)
        if found is None:
            raise HTTPException(status_code=404, detail="Trip plan not found.")
        plan, owner_id, _ = found
        assert_owner(owner_id, caller)
        effective_city = plan.city_id
        budget = build_budget_summary(db, plan)

    try:
        city_cfg = load_city_config(effective_city)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown city_id: {effective_city!r}") from exc
    all_places = load_places_from_db(db, effective_city)
    safety = load_city_safety(city_cfg)

    try:
        return answer_travel_query(
            req=req,
            plan=plan,
            budget=budget,
            safety=safety,
            all_places=all_places,
            city_cfg=city_cfg,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
