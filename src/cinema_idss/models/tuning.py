"""
Hyperparameter search with time-series cross-validation (proposal Frame 04).

Folds expand month by month through 2025: fit on January up to month m-2,
early-stop on month m-1 and score month m, so the scored month never chooses
the number of trees. A random K-fold split would let the model peek at future weeks of
the same film, which makes held-out error look better than it will be in use.
The score is mean Poisson deviance, the loss the model itself minimises.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import numpy as np
import optuna
import pandas as pd
from sklearn.metrics import mean_poisson_deviance

from cinema_idss.config import models_config, models_dir, reports_dir
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import (
    TARGET,
    TUNED_PARAMS_FILE,
    config_params,
    fit_mean_model,
    predict_mean,
)
from cinema_idss.models.history import load_history, split_periods

logger = logging.getLogger(__name__)

_INT_PARAMS = {"num_leaves", "min_child_samples"}
_LOG_PARAMS = {"learning_rate", "min_child_samples", "reg_lambda"}


Fold = tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]


def time_series_folds(train: pd.DataFrame) -> list[Fold]:
    """Expanding-window folds of (fit: months < m-1, stop: month m-1, score: month m)."""
    first = int(models_config()["tuning"]["first_validation_month"])
    months = train["date"].dt.month
    return [(train[months < m - 1], train[months == m - 1], train[months == m])
            for m in range(first, 13) if (months == m).any()]


def cv_deviance(folds: list[Fold], params: dict[str, Any], seed: int) -> float:
    """Mean Poisson deviance on the scored months."""
    scores = []
    for fit_df, stop_df, score_df in folds:
        x_fit = build_features(fit_df, at_reference_price=False)
        x_stop = build_features(stop_df, at_reference_price=False)
        x_score = build_features(score_df, at_reference_price=False)
        model = fit_mean_model(x_fit, fit_df[TARGET], x_stop, stop_df[TARGET], params, seed)
        pred = np.clip(predict_mean(model, x_score), 1e-6, None)
        scores.append(mean_poisson_deviance(score_df[TARGET], pred))
    return float(np.mean(scores))


def _suggest(trial: optuna.Trial) -> dict[str, Any]:
    params: dict[str, Any] = {}
    for name, (low, high) in models_config()["tuning"]["search"].items():
        log = name in _LOG_PARAMS
        if name in _INT_PARAMS:
            params[name] = trial.suggest_int(name, int(low), int(high), log=log)
        else:
            params[name] = trial.suggest_float(name, float(low), float(high), log=log)
    return params


def tune_forecaster(seed: int = 42, n_trials: int | None = None) -> dict[str, Any]:
    """Search the configured ranges, save the best parameters and the full trial log."""
    trials = int(n_trials or models_config()["tuning"]["n_trials"])
    folds = time_series_folds(split_periods(load_history())["train"])
    default_score = cv_deviance(folds, config_params(), seed)

    optuna.logging.set_verbosity(optuna.logging.WARNING)
    study = optuna.create_study(direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(lambda t: cv_deviance(folds, _suggest(t), seed), n_trials=trials)

    best = dict(study.best_params)
    models_dir().mkdir(parents=True, exist_ok=True)
    (models_dir() / TUNED_PARAMS_FILE).write_text(json.dumps(best, indent=2))
    results = reports_dir() / "results"
    results.mkdir(parents=True, exist_ok=True)
    # No timestamps or durations: a rerun with the same seed must leave the file unchanged.
    trial_log = study.trials_dataframe(attrs=("number", "value", "params", "state"))
    trial_log.to_csv(results / "tuning_trials.csv", index=False)
    summary = pd.DataFrame([
        {"setting": "config defaults", "cv_poisson_deviance": default_score},
        {"setting": "optuna best", "cv_poisson_deviance": float(study.best_value), **best},
    ])
    summary["n_folds"] = len(folds)
    summary["n_trials"] = trials
    summary.to_csv(results / "tuning_summary.csv", index=False)
    logger.info("Tuning: CV deviance %.4f (defaults) -> %.4f (best of %d trials, %d folds)",
                default_score, study.best_value, trials, len(folds))
    return best
