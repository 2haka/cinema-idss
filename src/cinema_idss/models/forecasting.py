"""
Demand forecaster: LightGBM for the mean, quantile LightGBM for the P10-P90 band.

Trained on the train period, early-stopped on the validation period, and scored
on the untouched test period against two baselines (a hall/day/slot profile
mean and a Poisson GLM), so the report can show whether the tree model earns
its complexity.
"""

from __future__ import annotations

import logging
from functools import cache
from pathlib import Path
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

from cinema_idss.config import evaluation_config, models_config, models_dir
from cinema_idss.models.features import FORECASTER_FEATURES, build_features
from cinema_idss.models.history import load_history, split_periods

logger = logging.getLogger(__name__)

FORECASTER_FILE = "forecaster.joblib"
TARGET = "tickets_sold"
_PROFILE_KEYS = ["hall_type_encoded", "day_of_week", "slot_hour"]


def _forecaster_path() -> Path:
    return models_dir() / FORECASTER_FILE


def _lgbm(objective: str, seed: int, alpha: float | None = None) -> lgb.LGBMRegressor:
    cfg = models_config()["forecaster"]
    params: dict[str, Any] = {
        "objective": objective,
        "n_estimators": cfg["n_estimators"],
        "learning_rate": cfg["learning_rate"],
        "num_leaves": cfg["num_leaves"],
        "min_child_samples": cfg["min_child_samples"],
        "subsample": cfg["subsample"],
        "subsample_freq": cfg["subsample_freq"],
        "colsample_bytree": cfg["colsample_bytree"],
        "random_state": seed,
        "deterministic": True,
        "force_row_wise": True,
        "verbose": -1,
    }
    if alpha is not None:
        params["alpha"] = alpha
    return lgb.LGBMRegressor(**params)


def _fit_early_stopped(model: lgb.LGBMRegressor, x_tr: pd.DataFrame, y_tr: pd.Series,
                       x_va: pd.DataFrame, y_va: pd.Series) -> lgb.LGBMRegressor:
    rounds = int(models_config()["forecaster"]["early_stopping_rounds"])
    model.fit(x_tr, y_tr, eval_set=[(x_va, y_va)],
              callbacks=[lgb.early_stopping(rounds, verbose=False)])
    return model


def _linear_design(features: pd.DataFrame) -> pd.DataFrame:
    """One-hot the categorical codes so the GLM baseline is not forced to be monotone in them."""
    categorical = ["hall_type_encoded", "origin_encoded", "genre_encoded",
                   "day_of_week", "slot_hour", "month"]
    numeric = features.drop(columns=categorical).fillna(0.0)
    numeric["log_prev_week_tps"] = np.log1p(numeric.pop("film_prev_week_tps"))
    numeric["log_price_ratio"] = np.log(numeric.pop("price_relative_to_base").clip(lower=1e-3))
    dummies = pd.get_dummies(features[categorical].astype(int).astype(str), dtype=float)
    return pd.concat([numeric, dummies], axis=1)


def _fit_baselines(x_tr: pd.DataFrame, y_tr: pd.Series) -> dict[str, Any]:
    profile = x_tr[_PROFILE_KEYS].assign(y=y_tr.to_numpy()).groupby(_PROFILE_KEYS)["y"].mean()
    design = _linear_design(x_tr)
    alpha = float(models_config()["forecaster"]["linear_baseline_alpha"])
    glm = PoissonRegressor(alpha=alpha, max_iter=1000).fit(design, y_tr)
    return {"naive_profile": profile, "naive_fallback": float(y_tr.mean()),
            "linear": glm, "linear_columns": list(design.columns)}


def train_forecaster(save: bool = True, seed: int = 42) -> dict[str, dict[str, float]]:
    """Fit the mean and quantile models plus baselines, and return test-period metrics."""
    cfg = models_config()["forecaster"]
    periods = split_periods(load_history())
    x_tr = build_features(periods["train"], at_reference_price=False)
    x_va = build_features(periods["validation"], at_reference_price=False)
    y_tr, y_va = periods["train"][TARGET], periods["validation"][TARGET]

    bundle: dict[str, Any] = {
        "lgbm": _fit_early_stopped(_lgbm(cfg["objective"], seed), x_tr, y_tr, x_va, y_va),
        "p10": _fit_early_stopped(_lgbm("quantile", seed, cfg["p10_quantile"]), x_tr, y_tr, x_va, y_va),
        "p90": _fit_early_stopped(_lgbm("quantile", seed, cfg["p90_quantile"]), x_tr, y_tr, x_va, y_va),
        "features": list(FORECASTER_FEATURES),
    }
    bundle.update(_fit_baselines(x_tr, y_tr))
    logger.info("LightGBM mean model stopped at %d trees", bundle["lgbm"].best_iteration_)

    if save:
        models_dir().mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, _forecaster_path())
        load_forecaster.cache_clear()
        logger.info("Saved forecaster to %s", _forecaster_path())
    return _score(bundle, periods["test"])


@cache
def load_forecaster() -> dict[str, Any]:
    """Load once per process; the API calls this on every request."""
    path = _forecaster_path()
    if not path.exists():
        raise FileNotFoundError(f"No trained forecaster at {path}. Run `make train` first.")
    bundle: dict[str, Any] = joblib.load(path)
    return bundle


def predict_demand(features: pd.DataFrame,
                   bundle: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Return (mean, p10, p90) tickets per showtime.

    The band comes from separate quantile models, so it is clipped to contain the
    mean; otherwise a manager could see a P10 above the forecast.
    """
    x = features[FORECASTER_FEATURES]
    mean = np.clip(bundle["lgbm"].predict(x), 0.0, None)
    p10 = np.clip(np.minimum(bundle["p10"].predict(x), mean), 0.0, None)
    p90 = np.maximum(bundle["p90"].predict(x), mean)
    return mean, p10, p90


def _predict_naive(bundle: dict[str, Any], features: pd.DataFrame) -> np.ndarray:
    keys = pd.MultiIndex.from_frame(features[_PROFILE_KEYS])
    profile = bundle["naive_profile"].reindex(keys).to_numpy()
    return np.where(np.isnan(profile), bundle["naive_fallback"], profile)


def _predict_linear(bundle: dict[str, Any], features: pd.DataFrame) -> np.ndarray:
    design = _linear_design(features).reindex(columns=bundle["linear_columns"], fill_value=0.0)
    return np.asarray(bundle["linear"].predict(design))


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    """MAPE only over shows above a minimum size, since near-empty shows make it explode."""
    err = predicted - actual
    min_tickets = float(evaluation_config()["mape_min_tickets"])
    big = actual >= min_tickets
    mape = float(np.mean(np.abs(err[big]) / actual[big])) if big.any() else float("nan")
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err ** 2))),
        "wape": float(np.sum(np.abs(err)) / max(np.sum(actual), 1.0)),
        "mape": mape,
    }


def _score(bundle: dict[str, Any], test: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Score at the prices actually charged, since that is what produced the observed sales."""
    features = build_features(test, at_reference_price=False)
    actual = test[TARGET].to_numpy(dtype=float)
    lgbm_mean = np.clip(bundle["lgbm"].predict(features), 0.0, None)
    return {
        "lgbm": _metrics(actual, lgbm_mean),
        "naive": _metrics(actual, _predict_naive(bundle, features)),
        "linear": _metrics(actual, _predict_linear(bundle, features)),
    }


def score_forecaster() -> dict[str, dict[str, float]]:
    """Test-period accuracy of the saved forecaster and its baselines, for the report."""
    return _score(load_forecaster(), split_periods(load_history())["test"])
