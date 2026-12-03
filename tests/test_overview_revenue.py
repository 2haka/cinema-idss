"""The overview's expected revenue must use the optimizer's demand model, unclamped."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

import cinema_idss.optimization.expected_revenue as er
from cinema_idss.simulation.cinema import reference_price
from cinema_idss.simulation.demand import expected_tickets_exact

_LAMBDA = 40.0
_ELASTICITY = 1.5


@pytest.fixture
def stub_models(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fixed forecast and elasticity so the test needs no trained artifacts."""
    monkeypatch.setattr(er, "load_forecaster", lambda: {})
    monkeypatch.setattr(er, "build_features", lambda df: df)
    monkeypatch.setattr(er, "predict_demand",
                        lambda feats, bundle: (np.full(len(feats), _LAMBDA),) * 3)
    monkeypatch.setattr(er, "load_elasticity", lambda: {})
    monkeypatch.setattr(er, "get_elasticity_for_segment", lambda seg, bundle: _ELASTICITY)


def _showtimes() -> pd.DataFrame:
    return pd.DataFrame({"date": [date(2026, 12, 8)], "slot_hour": [19], "week_of_run": [3],
                         "hall_type": ["standard"], "capacity": [150]})


def test_matches_optimizer_formula(stub_models: None) -> None:
    (revenue,) = er.expected_ticket_revenue(_showtimes(), [[39.0]])
    expected = 39.0 * expected_tickets_exact(_LAMBDA, 39.0, reference_price("standard"),
                                             _ELASTICITY, 150)
    assert revenue[0] == pytest.approx(expected)


def test_worse_price_is_reported_not_clamped(stub_models: None) -> None:
    """With elasticity > 1, a deep discount loses revenue and the number must show it."""
    discounted, listed = er.expected_ticket_revenue(_showtimes(), [[10.0], [39.0]])
    assert discounted[0] < listed[0]
