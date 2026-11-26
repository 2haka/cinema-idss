"""
Template-based narrative generator for price recommendations.

No LLM. Generates a plain-English explanation of why a price was recommended
and what difference it makes in expected occupancy and revenue.
"""

from __future__ import annotations

from datetime import date, time

from cinema_idss.optimization.optimizer import OptimizationResult
from cinema_idss.simulation.cinema import base_price as get_base_price

_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_SLOT_NAMES = {13: "13:00", 16: "16:00", 19: "19:00", 22: "22:00", 0: "00:30"}


def generate_narrative(
    result: OptimizationResult,
    film_title: str,
    hall_type: str,
    d: date,
    slot: time,
    week_of_run: int,
    shap_top_drivers: list | None = None,
) -> str:
    """
    Return a 3-5 sentence plain-English explanation of the recommendation.

    Example:
        "Recommended SAR 31 instead of 39.
         Expected demand is low (Monday 13:00, 4th week of run).
         At 39 we expect 22 tickets (15%); at 31 we expect 34 tickets (23%)
         and SAR 196 more revenue."
    """
    rec = int(result.recommended_price)
    base = int(result.base_price)
    exp_tix = int(round(result.expected_tickets))
    exp_occ = result.expected_occupancy
    cap = result.capacity
    exp_rev = result.expected_revenue

    # Find base-price expectations from the revenue curve
    base_row = next((r for r in result.price_vs_revenue if int(r["price"]) == base), None)
    base_tix = int(round(base_row["exp_tickets"])) if base_row else int(round(result.expected_tickets))
    base_rev = base_row["exp_revenue"] if base_row else exp_rev
    base_occ_pct = int(round(base_tix / cap * 100)) if cap > 0 else 0
    rec_occ_pct = int(round(exp_tix / cap * 100)) if cap > 0 else 0

    day_name = _DAY_NAMES[d.weekday()]
    slot_name = _SLOT_NAMES.get(slot.hour, slot.strftime("%H:%M"))
    week_label = f"{week_of_run}{'st' if week_of_run==1 else 'nd' if week_of_run==2 else 'rd' if week_of_run==3 else 'th'} week of run"

    # Choose demand framing
    if exp_occ < 0.20:
        demand_description = "very low"
    elif exp_occ < 0.40:
        demand_description = "low"
    elif exp_occ < 0.65:
        demand_description = "moderate"
    elif exp_occ < 0.85:
        demand_description = "strong"
    else:
        demand_description = "very strong"

    if rec == base:
        line1 = f"Recommended SAR {rec} — the base price. No adjustment needed."
        line2 = f"Expected demand is {demand_description} ({day_name} {slot_name}, {week_label})."
        line3 = f"At SAR {rec} we expect {exp_tix} tickets ({rec_occ_pct}% occupancy)."
        return f"{line1} {line2} {line3}"

    if rec < base:
        rev_diff = int(round(exp_rev - base_rev))
        sign = "+" if rev_diff >= 0 else "−"
        abs_diff = abs(rev_diff)
        line1 = f"Recommended SAR {rec} instead of {base}."
        line2 = f"Expected demand is {demand_description} ({day_name} {slot_name}, {week_label})."
        line3 = (
            f"At SAR {base} we expect {base_tix} tickets ({base_occ_pct}% occupancy); "
            f"at SAR {rec} we expect {exp_tix} tickets ({rec_occ_pct}%) "
            f"and SAR {abs_diff:,} {'more' if rev_diff >= 0 else 'less'} revenue."
        )
    else:
        rev_diff = int(round(exp_rev - base_rev))
        line1 = f"Recommended SAR {rec} instead of {base}."
        line2 = f"Demand is {demand_description} ({day_name} {slot_name}, {week_label})."
        line3 = (
            f"At SAR {base} we expect {base_tix} tickets ({base_occ_pct}% occupancy); "
            f"at SAR {rec} we expect {exp_tix} tickets ({rec_occ_pct}%) "
            f"and SAR {abs(rev_diff):,} more revenue."
        )

    # Rule binding note
    if result.rule_trace.binding_rules:
        rule_names = ", ".join(result.rule_trace.binding_rules)
        line4 = f"Note: the following rules constrained the price: {rule_names}."
        return f"{line1} {line2} {line3} {line4}"

    return f"{line1} {line2} {line3}"
