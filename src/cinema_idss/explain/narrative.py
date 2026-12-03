"""
Template narrative for a price recommendation.

No LLM: every sentence is filled from the price story, so the text states exactly
what the models and rules did and nothing else.
"""

from __future__ import annotations

import math

from cinema_idss.explain.price_story import PriceStory, binding_rule_text

PRICE_STEP_FOR_EXAMPLE = 0.10  # "a 10% price rise loses X% of tickets"


def price_narrative(story: PriceStory, p10: float | None = None, p90: float | None = None) -> str:
    """Three to five sentences: the price, why the audience allows it, seats, rules, payoff."""
    rec, lp = story.recommended_price, story.list_price
    if rec == lp:
        opening = f"SAR {rec}, the list price."
    else:
        opening = f"SAR {rec} instead of the list price of SAR {lp}."

    loss = (1 - math.exp(-story.elasticity * PRICE_STEP_FOR_EXAMPLE)) * 100
    reaction = _reaction(story.elasticity)
    sensitivity = (
        f"{story.audience} {reaction} (elasticity {story.elasticity:.2f}: "
        f"a 10% higher price loses about {loss:.0f}% of tickets), "
        f"so revenue peaks near SAR {story.sensitivity_price}."
    )

    band = f" (likely {p10:.0f}-{p90:.0f})" if p10 is not None and p90 is not None else ""
    if story.seats_price != story.sensitivity_price:
        seats = (f"The forecast is {story.forecast:.0f} tickets{band} for {story.seats} seats, "
                 f"so busy showings could sell out and the price rises to SAR {story.seats_price}.")
    else:
        seats = (f"The forecast is {story.forecast:.0f} tickets{band} for "
                 f"{story.seats} seats, so seats do not run short.")

    parts = [opening, sensitivity, seats]
    rule_text = binding_rule_text(story)
    if rule_text:
        parts.append(f"{rule_text[0].upper() + rule_text[1:]} holds it at SAR {rec}.")

    if story.list_revenue > 0 and rec != lp:
        change = (story.expected_revenue / story.list_revenue - 1) * 100
        parts.append(
            f"Expected {story.expected_tickets:.0f} tickets and SAR {story.expected_revenue:,.0f}, "
            f"against {story.list_tickets:.0f} tickets and SAR {story.list_revenue:,.0f} "
            f"at the list price ({change:+.0f}%)."
        )
    else:
        parts.append(f"Expected {story.expected_tickets:.0f} tickets and "
                     f"SAR {story.expected_revenue:,.0f}.")
    return " ".join(parts)


def _reaction(elasticity: float) -> str:
    """Elasticity above 1 means a price rise loses revenue; below 1 it gains revenue."""
    if elasticity > 1:
        return "are price-sensitive"
    if elasticity >= 0.8:
        return "react only mildly to price"
    return "barely react to price"
