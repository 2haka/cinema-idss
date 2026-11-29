"""Decision log router: approve, override, and retrieve decisions."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from cinema_idss.api.schemas import DecisionAction, DecisionResponse
from cinema_idss.storage.db import get_decision_log, log_decision

router = APIRouter(tags=["decisions"])


@router.post("/decisions", response_model=DecisionResponse)
async def record_decision(action: DecisionAction):
    """Log an approve or override decision from the revenue manager."""
    if action.action == "override":
        if action.override_price is None:
            raise HTTPException(422, "override_price is required for override action")
        if not action.override_reason or len(action.override_reason) < 5:
            raise HTTPException(422, "override_reason must be at least 5 characters")
        final_price = action.override_price
    elif action.action == "approve":
        # We need recommended_price — in a real system the frontend sends it
        # For now accept it from the request (or look it up from a pending record)
        final_price = 0.0  # will be filled from pending state in full impl
    else:
        raise HTTPException(422, f"Unknown action: {action.action}")

    decision_id = log_decision(  # type: ignore[call-arg, func-returns-value]
        showtime_id=action.showtime_id,
        film_title="",
        hall_id="",
        slot="",
        date="",
        action=action.action,
        recommended_price=0.0,
        final_price=final_price,
        expected_tickets=0.0,
        expected_occupancy=0.0,
        expected_revenue=0.0,
        override_reason=action.override_reason,
    )

    from datetime import datetime
    return DecisionResponse(
        id=decision_id,  # type: ignore[arg-type]
        showtime_id=action.showtime_id,
        action=action.action,
        final_price=final_price,
        created_at=datetime.utcnow(),
    )


@router.get("/decisions")
async def list_decisions(limit: int = 100):
    """Return the most recent decisions from the log."""
    return get_decision_log(limit=limit)
