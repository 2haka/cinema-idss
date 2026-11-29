"""
Price optimizer.

For each showtime, evaluates candidate prices on a SAR 1 grid within
knowledge-base bounds. Maximizes expected revenue; breaks ties toward
the lower price. Uses the exact truncated-Poisson formula for E[tickets].
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from cinema_idss.knowledge.rule_engine import RuleTrace, apply_rules
from cinema_idss.knowledge.rules import BusinessRules, load_rules
from cinema_idss.simulation.cinema import base_price as get_base_price
from cinema_idss.simulation.cinema import reference_price
from cinema_idss.simulation.demand import expected_tickets_exact


@dataclass
class OptimizationResult:
    recommended_price: float
    base_price: float
    expected_tickets: float
    expected_occupancy: float
    expected_revenue: float
    capacity: int
    rule_trace: RuleTrace
    price_vs_revenue: list[dict]  # [{price, exp_tickets, exp_revenue}] for revenue curve

    @property
    def revenue_change_vs_base(self) -> float:
        base_rev = next(
            (r["exp_revenue"] for r in self.price_vs_revenue if r["price"] == self.base_price),
            None,
        )
        if base_rev is None:
            return 0.0
        return self.expected_revenue - base_rev


def optimize_price(
    hall_type: str,
    capacity: int,
    slot_hour: int,
    week_of_run: int,
    lambda_forecast: float,
    elasticity_estimate: float,
    previous_day_price: float | None = None,
    rules: BusinessRules | None = None,
    concession_per_attendee: float = 0.0,
) -> OptimizationResult:
    """
    Find the revenue-maximizing price on a SAR 1 grid within knowledge-base bounds.

    Returns the recommended price plus a full revenue curve for the UI.
    """
    if rules is None:
        rules = load_rules()

    bounds = rules.price_bounds.for_hall_type(hall_type)
    ref_p = reference_price(hall_type)
    bp = get_base_price(hall_type, _hour_to_time(slot_hour))

    # Grid: SAR 1 steps from hard floor to hard cap
    p_min = int(math.ceil(bounds.floor))
    p_max = int(math.floor(bounds.cap))
    candidates = list(range(p_min, p_max + 1))

    best_price = float(bp)
    best_revenue = -1.0
    curve: list[dict] = []

    for p in candidates:
        # Apply rules to this candidate price
        trace = apply_rules(
            float(p),
            hall_type=hall_type,
            slot_hour=slot_hour,
            week_of_run=week_of_run,
            previous_day_price=previous_day_price,
            rules=rules,
        )
        effective_p = trace.output_price

        exp_tix = expected_tickets_exact(lambda_forecast, effective_p, ref_p, elasticity_estimate, capacity)
        ticket_revenue = effective_p * exp_tix
        concession_revenue = concession_per_attendee * exp_tix
        total_revenue = ticket_revenue + concession_revenue

        curve.append({
            "price": effective_p,
            "exp_tickets": round(exp_tix, 2),
            "exp_revenue": round(total_revenue, 2),
        })

        # Maximize revenue; break ties toward lower price (< not <=)
        if total_revenue > best_revenue:
            best_revenue = total_revenue
            best_price = effective_p

    # Guard: if recommended price has lower revenue than list price, fall back to list price
    list_price_tix = expected_tickets_exact(lambda_forecast, float(bp), ref_p, elasticity_estimate, capacity)
    list_price_revenue = float(bp) * list_price_tix + concession_per_attendee * list_price_tix
    if best_revenue < list_price_revenue:
        best_price = float(bp)
        best_revenue = list_price_revenue

    # Build final rule trace for the recommended price
    final_trace = apply_rules(
        best_price,
        hall_type=hall_type,
        slot_hour=slot_hour,
        week_of_run=week_of_run,
        previous_day_price=previous_day_price,
        rules=rules,
    )
    exp_tix = expected_tickets_exact(lambda_forecast, best_price, ref_p, elasticity_estimate, capacity)
    ticket_rev = best_price * exp_tix
    concession_rev = concession_per_attendee * exp_tix

    return OptimizationResult(
        recommended_price=best_price,
        base_price=float(bp),
        expected_tickets=exp_tix,
        expected_occupancy=exp_tix / capacity if capacity > 0 else 0.0,
        expected_revenue=ticket_rev + concession_rev,
        capacity=capacity,
        rule_trace=final_trace,
        price_vs_revenue=_deduplicate_curve(curve),
    )


def _deduplicate_curve(curve: list[dict]) -> list[dict]:
    """Collapse duplicate effective prices (after rule application) keeping highest revenue."""
    seen: dict[float, dict] = {}
    for entry in curve:
        p = entry["price"]
        if p not in seen or entry["exp_revenue"] > seen[p]["exp_revenue"]:
            seen[p] = entry
    return sorted(seen.values(), key=lambda x: x["price"])


def _hour_to_time(hour: int):
    from datetime import time
    return time(hour, 0)
