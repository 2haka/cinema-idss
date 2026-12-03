"""Model status and the feedback-loop retrain (proposal objective 06)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter

from cinema_idss.config import demo_today
from cinema_idss.models.feedback import model_status, retrain_with_feedback
from cinema_idss.storage.db import log_decision

router = APIRouter(prefix="/models", tags=["models"])


@router.get("/status")
def status() -> dict[str, Any]:
    """What the live models have learned from, and every past retrain."""
    return model_status()


@router.post("/retrain")
def retrain() -> dict[str, Any]:
    """Add all shows completed since the last training and refit both live models."""
    result = retrain_with_feedback()
    if not result["retrained"]:
        return result
    log_decision({
        "date": demo_today().isoformat(),
        "action": "model_retrained",
        "override_reason": (f"Retrained on {result['new_shows_added']} new completed shows; "
                            f"holdout WAPE {result['before_wape']:.3f} -> "
                            f"{result['after_wape']:.3f}"),
        "created_at": datetime.utcnow(),
    })
    return result
