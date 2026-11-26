"""
Policy implementations for the evaluation experiment.

P0 — Current practice (list prices + bank promotions)
P1 — Single fixed price per hall type
P2 — Tiered day/night (current list prices, no promotions)
P3 — IDSS recommended (LightGBM + elasticity optimizer + rules)
P4 — Oracle (true lambda and elasticity, optimizer, no model error)

All policies receive the same lambda draws (common random numbers).
"""

from __future__ import annotations

import numpy as np
from datetime import date, time

from cinema_idss.knowledge.rules import BusinessRules, load_rules
from cinema_idss.optimization.optimizer import optimize_price
from cinema_idss.simulation.cinema import base_price as get_base_price, reference_price
from cinema_idss.simulation.demand import (
    compute_elasticity_for_showtime,
    expected_demand,
    tickets_sold,
)


def policy_p0(
    hall_type: str,
    slot: time,
    list_price: float,
    lam: float,
    ref_p: float,
    elasticity: float,
    capacity: int,
    rng: np.random.Generator,
    promo_cfg: dict,
    is_promo_week: bool,
) -> tuple[float, int, float]:
    """Current practice: list price + bank promotions. Returns (price, tickets, revenue)."""
    if is_promo_week:
        effective_price = list_price * (1 - float(promo_cfg["promo_week_discount"]))
    else:
        promo_frac = rng.uniform(
            float(promo_cfg["promo_ticket_fraction_min"]),
            float(promo_cfg["promo_ticket_fraction_max"]),
        )
        bogo_frac = float(promo_cfg["bogo_fraction"])
        effective_price = (
            (1 - promo_frac - bogo_frac) * list_price
            + promo_frac * list_price * 0.5
            + bogo_frac * list_price * 0.5
        )

    sold = tickets_sold(lam, effective_price, ref_p, elasticity, capacity, rng)
    return float(effective_price), sold, float(effective_price) * sold


def policy_p1(
    hall_type: str,
    capacity: int,
    lam: float,
    ref_p: float,
    elasticity: float,
    rng: np.random.Generator,
) -> tuple[float, int, float]:
    """Single fixed price: overall average price SAR 49 weighted to hall type."""
    _fixed = {"standard": 39.0, "premium": 55.0, "imax": 70.0, "vip": 120.0}
    p = _fixed.get(hall_type, 39.0)
    sold = tickets_sold(lam, p, ref_p, elasticity, capacity, rng)
    return p, sold, p * sold


def policy_p2(
    hall_type: str,
    slot: time,
    capacity: int,
    lam: float,
    ref_p: float,
    elasticity: float,
    rng: np.random.Generator,
) -> tuple[float, int, float]:
    """Tiered day/night: current list prices, no promotions."""
    p = get_base_price(hall_type, slot)
    sold = tickets_sold(lam, p, ref_p, elasticity, capacity, rng)
    return float(p), sold, float(p) * sold


def policy_p3(
    hall_type: str,
    slot: time,
    capacity: int,
    week_of_run: int,
    lambda_forecast: float,
    elasticity_estimate: float,
    lam_true: float,
    elasticity_true: float,
    rules: BusinessRules,
    rng: np.random.Generator,
    previous_day_price: float | None = None,
) -> tuple[float, int, float]:
    """IDSS: LightGBM forecast + estimated elasticity + optimizer + rules."""
    res = optimize_price(
        hall_type=hall_type,
        capacity=capacity,
        slot_hour=slot.hour,
        week_of_run=week_of_run,
        lambda_forecast=lambda_forecast,
        elasticity_estimate=elasticity_estimate,
        previous_day_price=previous_day_price,
        rules=rules,
    )
    p = res.recommended_price
    ref_p = reference_price(hall_type)
    # Realize using true demand (rng draws are shared across policies via common random numbers)
    sold = tickets_sold(lam_true, p, ref_p, elasticity_true, capacity, rng)
    return float(p), sold, float(p) * sold


def policy_p4(
    hall_type: str,
    slot: time,
    capacity: int,
    week_of_run: int,
    lam_true: float,
    elasticity_true: float,
    rules: BusinessRules,
    rng: np.random.Generator,
    previous_day_price: float | None = None,
) -> tuple[float, int, float]:
    """Oracle: true lambda and elasticity through the optimizer (upper bound)."""
    res = optimize_price(
        hall_type=hall_type,
        capacity=capacity,
        slot_hour=slot.hour,
        week_of_run=week_of_run,
        lambda_forecast=lam_true,
        elasticity_estimate=elasticity_true,
        previous_day_price=previous_day_price,
        rules=rules,
    )
    p = res.recommended_price
    ref_p = reference_price(hall_type)
    sold = tickets_sold(lam_true, p, ref_p, elasticity_true, capacity, rng)
    return float(p), sold, float(p) * sold
