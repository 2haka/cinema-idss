"""
Pricing policies compared in the evaluation.

P0 - Current practice: list prices plus bank-card promotions
P1 - Single fixed price per hall type
P2 - Weekday/weekend tiers on the day/night list prices, no promotions
P3 - IDSS: forecast lambda + estimated elasticity + optimizer + business rules
P4 - Oracle: the same optimizer fed the hidden lambda and elasticity (upper bound)

Each function only sets the price. Sales are drawn by the runner from the same
hidden demand for every policy (common random numbers), so differences in
revenue come from prices alone.
"""

from __future__ import annotations

from datetime import time

import numpy as np

from cinema_idss.config import evaluation_config
from cinema_idss.knowledge.rules import BusinessRules
from cinema_idss.optimization.optimizer import optimize_price
from cinema_idss.simulation.cinema import base_price as get_base_price

PROMO_DISCOUNT = 0.5  # bank-card offers and buy-one-get-one both halve the ticket price


def price_p0(list_price: float, promo_cfg: dict, is_promo_week: bool,
             rng: np.random.Generator) -> float:
    """Average price paid under current practice: some tickets go at half price."""
    if is_promo_week:
        return list_price * (1 - float(promo_cfg["promo_week_discount"]))
    promo_frac = rng.uniform(float(promo_cfg["promo_ticket_fraction_min"]),
                             float(promo_cfg["promo_ticket_fraction_max"]))
    discounted = promo_frac + float(promo_cfg["bogo_fraction"])
    return list_price * (1 - discounted) + list_price * PROMO_DISCOUNT * discounted


def price_p1(hall_type: str) -> float:
    """Single fixed price per hall type, from config/evaluation.yaml."""
    return float(evaluation_config()["fixed_prices"][hall_type])


def price_p2(hall_type: str, slot: time, is_weekend: bool) -> float:
    """Weekday/weekend tiers on top of the day/night list prices."""
    premium = float(evaluation_config()["weekend_tier_premium"]) if is_weekend else 0.0
    return float(round(float(get_base_price(hall_type, slot)) * (1.0 + premium)))


def price_optimized(hall_type: str, capacity: int, slot_hour: int, week_of_run: int,
                    lam: float, elasticity: float, rules: BusinessRules,
                    previous_day_price: float | None = None) -> float:
    """P3 with forecasts and estimates, P4 with the hidden truth: same optimizer and rules."""
    return float(optimize_price(
        hall_type=hall_type, capacity=capacity, slot_hour=slot_hour,
        week_of_run=week_of_run, lambda_forecast=lam, elasticity_estimate=elasticity,
        previous_day_price=previous_day_price, rules=rules,
    ).recommended_price)
