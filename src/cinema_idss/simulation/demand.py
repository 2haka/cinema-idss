"""
Hidden demand model — the ground truth.

This module is ONLY used by the simulator and the oracle policy (P4).
The demand forecaster (models/) must never import from here.
Tests in test_no_leakage.py enforce this boundary.

Formula (BRIEF_V2 §12 adds rating_effect):
    lambda = base * film_appeal * decay^(week_of_run - 1)
             * day_factor * slot_factor * season_index
             * event_factor * hall_factor * rating_effect * exp(noise)
    demand(p) = lambda * exp(-elasticity * (p / reference_price - 1))
    tickets_sold = min(Poisson(demand(p)), capacity)

    rating_effect = clip(1 + k * (vote_average - 6.5), 0.80, 1.25)
                  when vote_count >= rating_reliable_min_vote_count; else 1.0
"""

from __future__ import annotations

from datetime import date, time

import numpy as np

from cinema_idss.config import simulation_config
from cinema_idss.simulation.calendar import (
    demand_segment,
    event_label,
    is_thursday_night_slot,
    season_index,
)


def _elasticity(d: date, slot: time, week_of_run: int) -> float:
    """Return the hidden price elasticity for a showtime."""
    cfg = simulation_config()["elasticities"]
    if week_of_run == 1:
        return cfg["opening_week"]
    seg = demand_segment(d, slot.hour)
    return cfg[seg]


def _rating_effect(vote_average: float, vote_count: int, cfg: dict) -> float:
    """
    Compute the rating multiplier for a film (BRIEF_V2 §12).

    Only applied when vote_count >= rating_reliable_min_vote_count.
    """
    min_count = int(cfg.get("rating_reliable_min_vote_count", 100))
    if vote_count < min_count:
        return 1.0
    k = float(cfg.get("rating_effect_k", 0.10))
    return float(np.clip(1.0 + k * (vote_average - 6.5), 0.80, 1.25))


def lambda_unconstrained(
    d: date,
    slot: time,
    film_appeal: float,
    week_of_run: int,
    hall_type: str,
    rng: np.random.Generator,
    vote_average: float = 7.0,
    vote_count: int = 0,
) -> float:
    """
    Compute the Poisson rate lambda at the reference price (before price effect).

    Returns the lambda used in demand(p) = lambda * exp(-elas * (p/ref - 1)).
    vote_average and vote_count feed rating_effect (BRIEF_V2 §12); defaults
    give a neutral multiplier of 1.0 so callers without rating data are unaffected.
    """
    cfg = simulation_config()["demand"]

    day_factor_map = {int(k): v for k, v in cfg["day_factors"].items()}
    day_factor = float(day_factor_map[d.weekday()])

    # Thursday night uplift
    if is_thursday_night_slot(d, slot.hour):
        day_factor = max(day_factor, float(cfg["thursday_night_factor"]))

    slot_key = slot.strftime("%H:%M")
    slot_factor = float(cfg["slot_factors"][slot_key])

    season = season_index(d)
    event = float(simulation_config()["demand"]["event_factors"].get(event_label(d), 1.0))
    hall_factor = float(cfg["hall_factors"][hall_type])
    decay = float(cfg["decay_per_week"]) ** (week_of_run - 1)
    noise = float(rng.normal(0, cfg["noise_std"]))
    rating = _rating_effect(vote_average, vote_count, cfg)

    lam = (
        float(cfg["base_lambda"])
        * film_appeal
        * decay
        * day_factor
        * slot_factor
        * season
        * event
        * hall_factor
        * rating
        * np.exp(noise)
    )
    return max(lam, 0.0)


def expected_demand(lam: float, price: float, ref_price: float, elasticity: float) -> float:
    """
    E[demand] = lambda * exp(-elasticity * (p / ref - 1)).

    Exponential (semi-log) demand: the price elasticity at price p is
    elasticity * p / ref, so `elasticity` is its value at the reference price and
    customers grow more price-sensitive as the price rises. Revenue therefore
    peaks at p = ref / elasticity, an interior optimum. A constant-elasticity curve
    has no such peak: revenue would only rise or only fall with price, pushing
    every recommendation to the floor or the cap.
    """
    if price <= 0 or ref_price <= 0:
        return lam
    return lam * float(np.exp(-elasticity * (price / ref_price - 1.0)))


def tickets_sold(lam: float, price: float, ref_price: float, elasticity: float,
                 capacity: int, rng: np.random.Generator) -> int:
    """Draw tickets sold: min(Poisson(demand(p)), capacity)."""
    mu = expected_demand(lam, price, ref_price, elasticity)
    drawn = int(rng.poisson(max(mu, 0.0)))
    return min(drawn, capacity)


def expected_tickets_exact(lam: float, price: float, ref_price: float,
                            elasticity: float, capacity: int) -> float:
    """
    Exact E[min(Poisson(mu), capacity)] using the truncated Poisson formula.

    Used by the optimizer — avoids Monte Carlo for speed and determinism.
    """
    from scipy.stats import poisson  # local import keeps startup fast

    mu = expected_demand(lam, price, ref_price, elasticity)
    if mu <= 0:
        return 0.0
    # E[min(X, C)] = sum_{k=0}^{C} k * P(X=k) + C * P(X > C)
    # = mu - sum_{k=C+1}^{inf} (k - C) * P(X=k)
    # Efficient: E[min(X,C)] = mu * (1 - P(X >= C+1)) + C * P(X >= C+1) ... no
    # Cleanest: use CDF
    # E[min(X,C)] = sum_{k=0}^{C-1} P(X > k)   [standard identity for non-negative integer RV]
    # = sum_{k=0}^{C-1} (1 - F(k))
    if capacity == 0:
        return 0.0
    survival = 1.0 - poisson.cdf(np.arange(capacity), mu)  # P(X > k) for k=0..C-1
    return float(np.sum(survival))


def compute_elasticity_for_showtime(d: date, slot: time, week_of_run: int) -> float:
    """Public wrapper — returns elasticity for a showtime (ground truth)."""
    return _elasticity(d, slot, week_of_run)
