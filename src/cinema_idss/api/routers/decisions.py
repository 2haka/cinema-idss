"""Decision log router: approve, override, and retrieve decisions."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException

from cinema_idss.api.routers.manager import (
    ApproveRequest,
    OverrideRequest,
    approve_showtime,
    override_showtime,
)
from cinema_idss.api.schemas import DecisionAction, DecisionResponse
from cinema_idss.storage.db import get_decision_log

router = APIRouter(tags=["decisions"])


@router.post("/decisions", response_model=DecisionResponse)
async def record_decision(action: DecisionAction) -> DecisionResponse:
    """Approve or override a recommendation; same path as the manager console's buttons."""
    if action.action == "approve":
        result = approve_showtime(action.showtime_id, ApproveRequest())
    elif action.action == "override":
        price = action.override_price if action.override_price is not None else action.final_price
        if price is None:
            raise HTTPException(422, "An override needs a price")
        result = override_showtime(action.showtime_id, OverrideRequest(
            price=price, reason=action.override_reason or ""))
    else:
        raise HTTPException(422, f"Unknown action: {action.action}")
    return DecisionResponse(showtime_id=action.showtime_id, action=action.action,
                            final_price=float(result["approved_price"]),
                            created_at=datetime.utcnow())


@router.get("/decisions")
async def list_decisions(limit: int = 100) -> list[dict]:
    """Return the most recent decisions from the log."""
    return get_decision_log(limit=limit)
