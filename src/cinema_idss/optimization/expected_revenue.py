"""
Expected ticket revenue for a batch of showtimes at given prices.

Uses the same demand model as the optimizer (forecast lambda at the reference
price, segment elasticity, capacity-truncated Poisson), so a dashboard total
and a per-showtime recommendation can never disagree about the same price.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import numpy as np
import pandas as pd

from cinema_idss.models.elasticity import (
    get_elasticity_for_segment,
    load_elasticity,
    segment_for_showtime,
)
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import load_forecaster, predict_demand
from cinema_idss.simulation.cinema import reference_price
from cinema_idss.simulation.demand import expected_tickets_exact


def expected_ticket_revenue(showtimes: pd.DataFrame,
                            price_sets: Sequence[Sequence[float]]) -> list[np.ndarray]:
    """
    Expected ticket revenue per showtime, once for each list of prices.

    Forecasting once and pricing several scenarios keeps comparisons such as
    IDSS-versus-fixed on identical demand assumptions.
    """
    lam, _, _ = predict_demand(build_features(showtimes), load_forecaster())
    bundle = load_elasticity()
    rows = showtimes.reset_index(drop=True)

    elasticities = np.array([
        get_elasticity_for_segment(segment_for_showtime(_as_date(d), int(h), int(w)), bundle)
        for d, h, w in zip(rows["date"], rows["slot_hour"], rows["week_of_run"], strict=True)
    ])
    refs = np.array([reference_price(str(h)) for h in rows["hall_type"]])
    capacities = rows["capacity"].to_numpy(dtype=int)

    results: list[np.ndarray] = []
    for prices in price_sets:
        tickets = np.array([
            expected_tickets_exact(float(lam[i]), float(p), refs[i], elasticities[i],
                                   int(capacities[i]))
            for i, p in enumerate(prices)
        ])
        results.append(np.asarray(prices, dtype=float) * tickets)
    return results


def _as_date(value: object) -> date:
    return pd.Timestamp(value).date()
