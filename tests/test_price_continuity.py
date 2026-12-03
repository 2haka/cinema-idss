"""Consecutive days of the same hall and slot must respect the day-to-day change limit."""

from datetime import time

import numpy as np
import pandas as pd

from cinema_idss.evaluation.runner import _chained_prices
from cinema_idss.knowledge.rules import load_rules


def test_chained_prices_never_jump_more_than_the_limit() -> None:
    rules = load_rules()
    days = pd.date_range("2026-04-01", periods=6, freq="D")
    frame = pd.DataFrame({
        "date": days, "hall_id": "std1", "slot": "19:00", "slot_time": time(19, 0),
        "hall_type": "standard", "capacity": 150, "slot_hour": 19, "week_of_run": 3,
        "list_price": 39.0,
    })
    # Alternate between very elastic and very inelastic days so the optimum swings widely.
    elasticity = np.array([2.5, 0.4, 2.5, 0.4, 2.5, 0.4])
    prices = _chained_prices(frame, rules, np.full(len(frame), 20.0), elasticity)
    steps = np.abs(np.diff(np.concatenate([[39.0], prices])))
    assert steps.max() <= rules.max_day_to_day_change + 1e-9
