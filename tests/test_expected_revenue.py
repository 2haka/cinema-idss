"""
Hand-computed expected revenue test.

Verifies E[min(Poisson(lambda), capacity)] * price using the
exact truncated Poisson formula from cinema_idss.simulation.demand.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from cinema_idss.simulation.demand import expected_tickets_exact


def _hand_compute_expected_tickets(lam: float, capacity: int) -> float:
    """E[min(X, C)] for X ~ Poisson(lam) using the survival sum formula."""
    total = 0.0
    for k in range(capacity):
        # P(X > k) = 1 - CDF(k)
        p_gt_k = 1.0 - sum(
            math.exp(-lam) * lam**j / math.factorial(j) for j in range(k + 1)
        )
        total += p_gt_k
    return total


@pytest.mark.parametrize(
    "lam,capacity",
    [
        (5.0, 10),    # moderate demand, well below capacity
        (15.0, 10),   # demand exceeds capacity (truncation active)
        (0.5, 150),   # very low demand, standard hall
    ],
)
def test_truncated_poisson_matches_exact_formula(lam: float, capacity: int) -> None:
    # expected_tickets_exact at price=ref_price with elasticity=1.0: mu = lam
    result = expected_tickets_exact(lam, price=100.0, ref_price=100.0, elasticity=1.0, capacity=capacity)
    expected = _hand_compute_expected_tickets(lam, capacity)
    assert abs(result - expected) < 0.01, (
        f"lam={lam}, cap={capacity}: got {result:.4f}, expected {expected:.4f}"
    )


def test_expected_revenue_hand_case() -> None:
    """
    Hand case: at price=70, ref=70, lam=60, cap=250.

    mu = 60 (no price adjustment since price == ref_price, any elasticity).
    E[min(Pois(60), 250)] ~ 60.0 (demand << capacity).
    Expected revenue = 60 * 70 = 4200 SAR.
    """
    lam = 60.0
    cap = 250
    price = 70.0

    et = expected_tickets_exact(lam, price=price, ref_price=price, elasticity=1.0, capacity=cap)
    rev = et * price

    assert abs(et - 60.0) < 1.0, f"Expected ~60 tickets, got {et:.2f}"
    assert abs(rev - 4200.0) < 100.0, f"Expected ~SAR 4200, got {rev:.2f}"


def test_truncation_at_full_capacity() -> None:
    """When lambda >> capacity the expected tickets must be very close to capacity."""
    lam = 1000.0
    cap = 150
    et = expected_tickets_exact(lam, price=50.0, ref_price=50.0, elasticity=1.0, capacity=cap)
    assert cap - 1 < et <= cap, f"Expected near {cap}, got {et:.2f}"
