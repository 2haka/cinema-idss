"""
Demand forecaster: LightGBM Poisson mean with a turnout offset, negative-binomial band.

Two stages share one recipe:
- "eval": fit on the train period, early-stopped on the validation period and
  scored on the untouched test period. Only the evaluation uses it.
- "live": fit on every showtime completed before a cut-off date. The API uses it,
  and retraining it on newer shows is the feedback loop (see models/feedback.py).
"""

from __future__ import annotations

import json
import logging
import warnings
from functools import cache
from pathlib import Path
from typing import Any

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson

from cinema_idss.config import models_config, models_dir
from cinema_idss.models.baselines import accuracy, fit_baselines, predict_linear, predict_naive
from cinema_idss.models.features import FORECASTER_FEATURES, build_features
from cinema_idss.models.history import live_periods, load_history, split_periods

logger = logging.getLogger(__name__)

FORECASTER_FILE = "forecaster.joblib"
TUNED_PARAMS_FILE = "tuned_params.json"
TARGET = "tickets_sold"
TURNOUT_FEATURE = "film_prev_week_tps"
# Turnout enters only as the offset: as a tree input it was capped at the 2025 range.
TREE_FEATURES = [f for f in FORECASTER_FEATURES if f != TURNOUT_FEATURE]
_TUNABLE = ("learning_rate", "num_leaves", "min_child_samples", "subsample",
            "colsample_bytree", "reg_lambda")


def forecaster_path(stage: str) -> Path:
    return models_dir() / stage / FORECASTER_FILE


def config_params() -> dict[str, Any]:
    """Hand-set defaults from config/models.yaml, the baseline the tuning must beat."""
    cfg = models_config()["forecaster"]
    return {k: cfg[k] for k in _TUNABLE if k in cfg}


def tree_params() -> dict[str, Any]:
    """Config defaults, overridden by the Optuna result when tuning has run."""
    params = config_params()
    tuned = models_dir() / TUNED_PARAMS_FILE
    if tuned.exists():
        params.update(json.loads(tuned.read_text()))
    return params


def make_lgbm(params: dict[str, Any], seed: int) -> lgb.LGBMRegressor:
    cfg = models_config()["forecaster"]
    return lgb.LGBMRegressor(
        objective="poisson", n_estimators=cfg["n_estimators"],
        subsample_freq=cfg["subsample_freq"], n_jobs=cfg["n_jobs"], random_state=seed,
        deterministic=True,
        force_row_wise=True, verbose=-1, **params,
    )


def turnout_offset(features: pd.DataFrame) -> np.ndarray:
    """
    Log of the film's recent turnout, used as a fixed offset in the Poisson model.

    Trees cannot predict beyond the turnout range seen in training, so a film twice
    as popular as anything in 2025 would be capped. With the offset, the trees learn
    how this showtime differs from the film's recent turnout, which scales naturally.
    """
    floor = float(models_config()["forecaster"]["turnout_offset_floor"])
    prev = features[TURNOUT_FEATURE].fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)
    return np.log(prev + floor)


def predict_mean(model: lgb.LGBMRegressor, features: pd.DataFrame) -> np.ndarray:
    raw = model.predict(features[TREE_FEATURES], raw_score=True)
    return np.exp(np.asarray(raw) + turnout_offset(features))


def fit_mean_model(x_tr: pd.DataFrame, y_tr: pd.Series, x_va: pd.DataFrame, y_va: pd.Series,
                   params: dict[str, Any], seed: int) -> lgb.LGBMRegressor:
    rounds = int(models_config()["forecaster"]["early_stopping_rounds"])
    model = make_lgbm(params, seed)
    # eval_set is deprecated in LightGBM 4.7, but its eval_X replacement silently drops
    # the validation set when combined with eval_init_score, which disables early stopping.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*'eval_set' is deprecated.*")
        model.fit(x_tr[TREE_FEATURES], y_tr, init_score=turnout_offset(x_tr),
                  eval_set=[(x_va[TREE_FEATURES], y_va)], eval_init_score=[turnout_offset(x_va)],
                  callbacks=[lgb.early_stopping(rounds, verbose=False)])
    return model


def _fit_dispersion(actual: np.ndarray, mean: np.ndarray) -> float:
    """Negative-binomial alpha (Var = mu + alpha mu^2) by moments on held-out shows."""
    excess = float(np.sum((actual - mean) ** 2 - mean))
    return max(excess / max(float(np.sum(mean ** 2)), 1e-9), 0.0)


def _band(mean: np.ndarray, alpha: float) -> tuple[np.ndarray, np.ndarray]:
    """P10 and P90 of a negative binomial around the forecast mean."""
    cfg = models_config()["forecaster"]
    mu = np.clip(mean, 1e-9, None)
    if alpha <= 0.0:
        return poisson.ppf(cfg["p10_quantile"], mu), poisson.ppf(cfg["p90_quantile"], mu)
    size = 1.0 / alpha
    prob = size / (size + mu)
    return (nbinom.ppf(cfg["p10_quantile"], size, prob),
            nbinom.ppf(cfg["p90_quantile"], size, prob))


def fit_forecaster(train: pd.DataFrame, valid: pd.DataFrame, seed: int = 42) -> dict[str, Any]:
    """Mean model, uncertainty band and baselines from one train/validation split."""
    x_tr = build_features(train, at_reference_price=False)
    x_va = build_features(valid, at_reference_price=False)
    y_tr, y_va = train[TARGET], valid[TARGET]
    params = tree_params()
    model = fit_mean_model(x_tr, y_tr, x_va, y_va, params, seed)
    alpha = _fit_dispersion(y_va.to_numpy(dtype=float), predict_mean(model, x_va))
    bundle: dict[str, Any] = {
        "lgbm": model, "dispersion": alpha, "features": list(TREE_FEATURES),
        "offset_baseline": float(np.mean(turnout_offset(x_tr))), "params": params,
        "trained_through": str(valid["date"].max().date()), "n_train": len(train) + len(valid),
    }
    bundle.update(fit_baselines(x_tr, y_tr))
    logger.info("Forecaster: %d trees, dispersion %.3f, data through %s",
                model.best_iteration_, alpha, bundle["trained_through"])
    return bundle


def save_forecaster(bundle: dict[str, Any], stage: str) -> None:
    path = forecaster_path(stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path)
    load_forecaster.cache_clear()


def train_forecaster(save: bool = True, seed: int = 42) -> dict[str, dict[str, float]]:
    """Evaluation-stage model; returns its test-period accuracy against the baselines."""
    periods = split_periods(load_history())
    bundle = fit_forecaster(periods["train"], periods["validation"], seed)
    if save:
        save_forecaster(bundle, "eval")
    return score_bundle(bundle, periods["test"])


def train_live_forecaster(as_of: pd.Timestamp, save: bool = True, seed: int = 42) -> dict[str, Any]:
    """Live-stage model on every completed show before as_of."""
    weeks = int(models_config()["live"]["validation_weeks"])
    periods = live_periods(load_history(), as_of, weeks)
    bundle = fit_forecaster(periods["train"], periods["validation"], seed)
    if save:
        save_forecaster(bundle, "live")
    return bundle


@cache
def load_forecaster(stage: str = "live") -> dict[str, Any]:
    """Load once per process; the API calls this on every request."""
    path = forecaster_path(stage)
    if not path.exists():
        raise FileNotFoundError(f"No trained {stage} forecaster at {path}. Run `make train`.")
    bundle: dict[str, Any] = joblib.load(path)
    return bundle


def predict_demand(features: pd.DataFrame,
                   bundle: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (mean, p10, p90) tickets per showtime."""
    mean = predict_mean(bundle["lgbm"], features)
    p10, p90 = _band(mean, float(bundle["dispersion"]))
    return mean, np.asarray(p10, dtype=float), np.asarray(p90, dtype=float)


def turnout_contribution(features: pd.DataFrame, bundle: dict[str, Any]) -> np.ndarray:
    """Turnout's effect on log demand relative to an average training film, for explanations."""
    return turnout_offset(features) - float(bundle["offset_baseline"])


def score_bundle(bundle: dict[str, Any], shows: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Accuracy at the prices actually charged, since those produced the observed sales."""
    features = build_features(shows, at_reference_price=False)
    actual = shows[TARGET].to_numpy(dtype=float)
    return {
        "lgbm": accuracy(actual, predict_mean(bundle["lgbm"], features)),
        "naive": accuracy(actual, predict_naive(bundle, features)),
        "linear": accuracy(actual, predict_linear(bundle, features)),
    }


def score_forecaster() -> dict[str, dict[str, float]]:
    """Test-period accuracy of the evaluation model and its baselines, for the report."""
    return score_bundle(load_forecaster("eval"), split_periods(load_history())["test"])
