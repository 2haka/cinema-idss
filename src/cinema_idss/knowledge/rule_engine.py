"""
Rule engine: applies business rules to constrain a recommended price.

Returns the final price and a trace of which rules fired, so the UI
can show exactly why the price was clipped or adjusted.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from cinema_idss.knowledge.rules import BusinessRules, load_rules
from cinema_idss.simulation.cinema import base_price as get_base_price


@dataclass
class RuleTrace:
    """Record of which rules changed or bounded the price."""
    input_price: float
    output_price: float
    rules_applied: list[str] = field(default_factory=list)
    binding_rules: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "input_price": self.input_price,
            "output_price": self.output_price,
            "rules_applied": self.rules_applied,
            "binding_rules": self.binding_rules,
        }


def apply_rules(
    candidate_price: float,
    hall_type: str,
    slot_hour: int,
    week_of_run: int,
    previous_day_price: float | None = None,
    rules: BusinessRules | None = None,
) -> RuleTrace:
    """
    Apply all business rules to a candidate price.

    Returns a RuleTrace with the final price and explanation.
    The price is always a whole riyal (rounded down to match brief: "break ties toward lower").
    """
    if rules is None:
        rules = load_rules()

    bounds = rules.price_bounds.for_hall_type(hall_type)
    base = get_base_price(hall_type, _hour_to_time(slot_hour))
    applied: list[str] = []
    binding: list[str] = []

    p = candidate_price

    # 1. Opening night cap
    if week_of_run == 1:
        opening_cap = base * rules.opening_night_cap_multiplier
        applied.append(f"opening_night_cap={opening_cap:.0f}")
        if p > opening_cap:
            p = opening_cap
            binding.append("opening_night_cap")

    # 2. Max deviation up from base
    dev_up_cap = base * (1 + rules.max_deviation_up)
    applied.append(f"max_deviation_up_cap={dev_up_cap:.0f}")
    if p > dev_up_cap:
        p = dev_up_cap
        binding.append("max_deviation_up")

    # 3. Max deviation down from base
    dev_down_floor = base * (1 - rules.max_deviation_down)
    applied.append(f"max_deviation_down_floor={dev_down_floor:.0f}")
    if p < dev_down_floor:
        p = dev_down_floor
        binding.append("max_deviation_down")

    # 4. Hard hall floor and cap
    applied.append(f"hall_floor={bounds.floor:.0f} hall_cap={bounds.cap:.0f}")
    if p < bounds.floor:
        p = bounds.floor
        binding.append("hall_floor")
    if p > bounds.cap:
        p = bounds.cap
        binding.append("hall_cap")

    # 5. Day-to-day change limit
    if previous_day_price is not None:
        max_change = rules.max_day_to_day_change
        applied.append(f"day_to_day_limit=±{max_change:.0f}")
        if p > previous_day_price + max_change:
            p = previous_day_price + max_change
            binding.append("day_to_day_up")
        elif p < previous_day_price - max_change:
            p = previous_day_price - max_change
            binding.append("day_to_day_down")

    # 6. Whole riyal (round down — brief: "break ties toward lower price")
    if rules.whole_riyal_prices:
        p = math.floor(p)
        applied.append("whole_riyal")

    # Final clamp to hard bounds (after rounding)
    p = max(bounds.floor, min(bounds.cap, p))

    return RuleTrace(
        input_price=candidate_price,
        output_price=float(p),
        rules_applied=applied,
        binding_rules=binding,
    )


def _hour_to_time(hour: int):  # type: ignore[return]
    from datetime import time
    return time(hour, 0)
