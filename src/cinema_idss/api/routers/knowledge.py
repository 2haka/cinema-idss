"""Knowledge base router: view and edit business rules with logging."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from cinema_idss.api.schemas import RuleUpdateRequest
from cinema_idss.config import business_rules_config, rule_edits, save_rule_edits
from cinema_idss.knowledge.rules import invalidate_rules_cache, load_rules
from cinema_idss.storage.db import get_rule_history, log_rule_change

router = APIRouter(tags=["knowledge"])


@router.get("/knowledge/rules")
async def get_rules():
    """Return the current business rules."""
    rules = load_rules()
    return rules.model_dump()


@router.put("/knowledge/rules")
async def update_rule(req: RuleUpdateRequest):
    """
    Update a single rule value.

    Changes are validated, logged, and the recommendation cache is invalidated.
    """
    current = business_rules_config()

    # Navigate to the key (supports dot notation: "price_bounds.standard.floor")
    keys = req.rule_key.split(".")
    obj = current
    for k in keys[:-1]:
        if k not in obj:
            raise HTTPException(400, f"Unknown rule key: {req.rule_key}")
        obj = obj[k]

    final_key = keys[-1]
    if final_key not in obj:
        raise HTTPException(400, f"Unknown rule key: {req.rule_key}")

    old_value = obj[final_key]
    obj[final_key] = req.new_value

    # Validate the new config
    try:
        load_rules(rules_dict=current)
    except Exception as e:
        raise HTTPException(422, f"Invalid rule value: {e}") from e

    # Save to the edits file; the committed, commented defaults stay untouched
    edits = rule_edits()
    node = edits
    for k in keys[:-1]:
        node = node.setdefault(k, {})
    node[final_key] = req.new_value
    save_rule_edits(edits)

    # Log the change
    log_rule_change(
        rule_key=req.rule_key,
        old_value=old_value,
        new_value=req.new_value,
        reason=req.reason,
    )

    # Invalidate cache so next recommendation uses new rules
    invalidate_rules_cache()

    return {"status": "updated", "rule": req.rule_key, "old": old_value, "new": req.new_value}


@router.get("/knowledge/history")
async def get_history(limit: int = 50):
    """Return rule change history."""
    return get_rule_history(limit=limit)
