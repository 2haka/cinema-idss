"""
Forecast baselines and accuracy metrics.

The tree model must beat two simple alternatives to justify itself: a profile
mean per hall type, weekday and slot, and a Poisson GLM on the same features.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

from cinema_idss.config import evaluation_config, models_config

PROFILE_KEYS = ["hall_type_encoded", "day_of_week", "slot_hour"]
_CATEGORICAL = ["hall_type_encoded", "origin_encoded", "genre_encoded",
                "day_of_week", "slot_hour", "month"]


def _linear_design(features: pd.DataFrame) -> pd.DataFrame:
    """One-hot the categorical codes so the GLM is not forced to be monotone in them."""
    numeric = features.drop(columns=_CATEGORICAL).fillna(0.0)
    numeric["log_prev_week_tps"] = np.log1p(numeric.pop("film_prev_week_tps"))
    dummies = pd.get_dummies(features[_CATEGORICAL].astype(int).astype(str), dtype=float)
    return pd.concat([numeric, dummies], axis=1)


def fit_baselines(x_tr: pd.DataFrame, y_tr: pd.Series) -> dict[str, Any]:
    profile = x_tr[PROFILE_KEYS].assign(y=y_tr.to_numpy()).groupby(PROFILE_KEYS)["y"].mean()
    design = _linear_design(x_tr)
    cfg = models_config()["forecaster"]
    glm = PoissonRegressor(alpha=float(cfg["linear_baseline_alpha"]),
                           max_iter=int(cfg["linear_baseline_max_iter"])).fit(design, y_tr)
    return {"naive_profile": profile, "naive_fallback": float(y_tr.mean()),
            "linear": glm, "linear_columns": list(design.columns)}


def predict_naive(bundle: dict[str, Any], features: pd.DataFrame) -> np.ndarray:
    keys = pd.MultiIndex.from_frame(features[PROFILE_KEYS])
    profile = bundle["naive_profile"].reindex(keys).to_numpy()
    return np.where(np.isnan(profile), bundle["naive_fallback"], profile)


def predict_linear(bundle: dict[str, Any], features: pd.DataFrame) -> np.ndarray:
    design = _linear_design(features).reindex(columns=bundle["linear_columns"], fill_value=0.0)
    return np.asarray(bundle["linear"].predict(design))


def accuracy(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """
    MAE, RMSE, WAPE, MAPE and bias of a forecast.

    MAPE only covers shows above a minimum size, since near-empty shows make it
    explode. Bias (total predicted / total actual - 1) is reported because a
    forecast can have a fine MAE while being systematically low.
    """
    err = predicted - actual
    min_tickets = float(evaluation_config()["mape_min_tickets"])
    big = actual >= min_tickets
    total = max(float(np.sum(actual)), 1.0)
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "wape": float(np.sum(np.abs(err)) / total),
        "mape": float(np.mean(np.abs(err[big]) / actual[big])) if big.any() else float("nan"),
        "bias": float(np.sum(predicted)) / total - 1.0,
    }
