"""Unit tests for the elasticity likelihood and forecaster feature construction."""

import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson

from cinema_idss.models.elasticity import _objective, _row_terms, get_elasticity_for_segment
from cinema_idss.models.features import FORECASTER_FEATURES, build_features


def test_censored_loglik_matches_poisson_survival():
    """A sold-out show contributes log P(Y >= capacity), not the Poisson pmf."""
    eta = np.log(np.array([30.0, 30.0]))
    y = np.array([25.0, 40.0])
    cap = np.array([150.0, 40.0])
    censored = np.array([False, True])
    ll, _ = _row_terms(eta, y, cap, censored)
    assert ll[1] == pytest.approx(np.log(poisson.sf(39, 30.0)), rel=1e-9)


def test_gradient_matches_finite_differences_with_censoring():
    """The analytic gradient drives both the fit and the CIs, so it must be exact."""
    rng = np.random.default_rng(42)
    n, k = 200, 4
    x = rng.normal(size=(n, k)) * 0.3
    x[:, 0] = 1.0
    theta = rng.normal(size=k) * 0.2 + np.array([2.5, 0, 0, 0])
    cap = np.full(n, 12.0)
    y = np.minimum(rng.poisson(np.exp(x @ theta)), cap).astype(float)
    censored = y >= cap
    assert censored.any(), "fixture must exercise the censored branch"
    penalty = np.full(k, 1e-3)

    _, grad = _objective(theta, x, y, cap, censored, penalty)
    step = 1e-6
    numeric = np.array([
        (_objective(theta + step * e, x, y, cap, censored, penalty)[0]
         - _objective(theta - step * e, x, y, cap, censored, penalty)[0]) / (2 * step)
        for e in np.eye(k)
    ])
    np.testing.assert_allclose(grad, numeric, rtol=1e-5, atol=1e-8)


def test_unknown_segment_raises():
    bundle = {"estimates": pd.DataFrame({"segment": ["weekday_day"], "elasticity": [1.5]})}
    assert get_elasticity_for_segment("weekday_day", bundle) == 1.5
    with pytest.raises(ValueError):
        get_elasticity_for_segment("not_a_segment", bundle)


def _raw_row(**overrides: object) -> pd.DataFrame:
    row = {
        "hall_type": "imax", "capacity": 250, "day_of_week": 4, "slot_hour": 19, "month": 7,
        "event": "eid_adha", "week_of_run": 2, "days_since_release": 9,
        "origin": "saudi", "genre": "Comedy", "runtime_minutes": 110,
        "vote_average": 7.2, "rating_reliable": 1, "film_prev_week_tps": 61.0,
        "price_relative_to_base": 0.8, "is_promo_week": 1,
    }
    row.update(overrides)
    return pd.DataFrame([row])


def test_features_pin_reference_price_for_forecasts():
    """The optimizer treats the forecast as demand at the reference price."""
    forecast = build_features(_raw_row())
    history = build_features(_raw_row(), at_reference_price=False)
    assert list(forecast.columns) == FORECASTER_FEATURES
    assert forecast.loc[0, "price_relative_to_base"] == 1.0
    assert forecast.loc[0, "is_promo_week"] == 0.0
    assert history.loc[0, "price_relative_to_base"] == 0.8
    assert forecast.loc[0, "is_eid_adha"] == 1.0
    assert forecast.loc[0, "is_weekend"] == 1.0


def test_unseen_category_and_missing_optional_columns():
    """New genres or rows without turnout history must not crash a live forecast."""
    raw = _raw_row(genre="Western").drop(columns=["film_prev_week_tps", "vote_average"])
    feats = build_features(raw)
    assert feats.loc[0, "genre_encoded"] == -1
    assert np.isnan(feats.loc[0, "film_prev_week_tps"])


def test_forecaster_fit_uses_the_validation_set_for_early_stopping():
    """Guards the LightGBM fit call: an API change once silently dropped the validation set."""
    from cinema_idss.models.forecasting import config_params, fit_mean_model
    from cinema_idss.models.history import load_history

    history = load_history()
    history = history[history["date"] < "2025-04-01"]
    train = history[history["date"] < "2025-03-01"]
    valid = history[history["date"] >= "2025-03-01"]
    model = fit_mean_model(build_features(train), train["tickets_sold"],
                           build_features(valid), valid["tickets_sold"], config_params(), seed=42)
    assert model.best_score_, "no validation scores: early stopping never saw the validation set"
    assert 0 < model.best_iteration_ < model.n_estimators
