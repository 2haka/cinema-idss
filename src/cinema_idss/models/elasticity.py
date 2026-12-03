"""
Price-elasticity estimator: one right-censored Poisson model with segment slopes.

    log E[demand] = controls + sum_s 1[segment = s] * (-elasticity_s) * (p / ref - 1)

Controls are film fixed effects (absorbing film appeal and rating), hall type,
day-by-slot cells, calendar events, month and week of run. Price variation inside
those cells comes from bank-card promotions and chain-wide promo weeks.

A sold-out show only tells us demand >= capacity, so it enters the likelihood
as P(Y >= capacity) instead of being dropped: dropping it would be selection on
the outcome, because discounted shows are the most likely to sell out.

No prior is placed on the elasticities. Confidence intervals use the robust
(sandwich) covariance because real and simulated demand are overdispersed.
"""

from __future__ import annotations

import logging
from datetime import date
from functools import cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammainc, gammaln

from cinema_idss.config import models_config, models_dir, reports_dir
from cinema_idss.models.history import before_test_period, load_history
from cinema_idss.simulation.calendar import demand_segment

logger = logging.getLogger(__name__)

ELASTICITY_FILE = "elasticity.joblib"
_LOG_FLOOR = -700.0  # exp() underflow guard for log-probabilities


def elasticity_path(stage: str) -> Path:
    return models_dir() / stage / ELASTICITY_FILE


def segment_for_showtime(d: date, hour: int, week_of_run: int) -> str:
    """
    Elasticity segment of one showtime; the single definition every caller uses.

    Opening week is its own segment because week of run is known in advance;
    otherwise the calendar's weekday-day / weekday-night / weekend-night split.
    """
    if week_of_run == 1:
        return "opening_week"
    return demand_segment(d, hour)


def assign_segments(df: pd.DataFrame) -> pd.Series:
    """Vectorised segment_for_showtime over a history frame."""
    keys = df[["date", "slot_hour", "week_of_run"]].drop_duplicates()
    lookup = {(d, h, w): segment_for_showtime(d.date(), int(h), int(w))
              for d, h, w in keys.itertuples(index=False)}
    return pd.Series([lookup[k] for k in zip(df["date"], df["slot_hour"], df["week_of_run"],
                                             strict=True)], index=df.index)


def _controls(df: pd.DataFrame) -> pd.DataFrame:
    """Nuisance design: intercept plus drop-first dummies, so the model is identified."""
    cells = df["day_of_week"].astype(str) + "_" + df["slot_hour"].astype(str)
    dummies = pd.get_dummies(
        pd.DataFrame({"film": df["film_id"], "hall": df["hall_type"], "cell": cells,
                      "event": df["event"], "month": df["month"].astype(str)}),
        drop_first=True, dtype=float,
    )
    dummies.insert(0, "intercept", 1.0)
    dummies["week_of_run"] = df["week_of_run"].astype(float)
    return dummies


def _design(df: pd.DataFrame, segments: list[str]) -> tuple[np.ndarray, list[str], int]:
    """Stack price columns (one per segment) in front of the controls."""
    seg = assign_segments(df)
    # Semi-log demand: the slope on the relative price is the elasticity at p = ref.
    neg_price = -(df["price_relative_to_base"].to_numpy(dtype=float) - 1.0)
    price_cols = np.column_stack([neg_price * (seg == s).to_numpy() for s in segments])
    controls = _controls(df)
    names = [f"elasticity_{s}" for s in segments] + list(controls.columns)
    return np.hstack([price_cols, controls.to_numpy()]), names, len(segments)


def _row_terms(eta: np.ndarray, y: np.ndarray, cap: np.ndarray,
               censored: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per-row log-likelihood and its derivative with respect to the linear predictor."""
    mu = np.exp(eta)
    ll = y * eta - mu
    score = y - mu
    if censored.any():
        c, m, e = cap[censored], mu[censored], eta[censored]
        log_surv = np.log(np.clip(gammainc(c, m), np.exp(_LOG_FLOOR), None))
        log_pmf_cm1 = (c - 1) * e - m - gammaln(c)
        ll[censored] = log_surv
        score[censored] = np.exp(e + log_pmf_cm1 - log_surv)
    return ll, score


def _objective(theta: np.ndarray, x: np.ndarray, y: np.ndarray, cap: np.ndarray,
               censored: np.ndarray, penalty: np.ndarray) -> tuple[float, np.ndarray]:
    eta = x @ theta
    ll, score = _row_terms(eta, y, cap, censored)
    n = len(y)
    value = float(-ll.sum() / n + 0.5 * float(penalty @ theta ** 2))
    grad = -(x.T @ score) / n + penalty * theta
    return value, grad


def _robust_covariance(theta: np.ndarray, x: np.ndarray, y: np.ndarray, cap: np.ndarray,
                       censored: np.ndarray, penalty: np.ndarray, step: float) -> np.ndarray:
    """Sandwich covariance H^-1 B H^-1, with H from finite differences of the exact gradient."""
    n, k = x.shape
    hessian = np.empty((k, k))
    for j in range(k):
        bump = np.zeros(k)
        bump[j] = step
        g_hi = _objective(theta + bump, x, y, cap, censored, penalty)[1]
        g_lo = _objective(theta - bump, x, y, cap, censored, penalty)[1]
        hessian[:, j] = (g_hi - g_lo) / (2 * step)
    hessian = 0.5 * (hessian + hessian.T) * n
    _, score = _row_terms(x @ theta, y, cap, censored)
    meat = (x * score[:, None]).T @ (x * score[:, None])
    bread = np.linalg.pinv(hessian)
    return np.asarray(bread @ meat @ bread)


def fit_elasticity(df: pd.DataFrame) -> pd.DataFrame:
    """Fit the censored model on observed sales and return estimates with 95% CIs."""
    cfg = models_config()["elasticity"]
    segments: list[str] = list(cfg["segments"])
    x, names, n_price = _design(df, segments)
    y = df["tickets_sold"].to_numpy(dtype=float)
    cap = df["capacity"].to_numpy(dtype=float)
    censored = (df["is_soldout"].to_numpy() == 1) | (y >= cap)

    penalty = np.full(x.shape[1], float(cfg["control_ridge"]))
    penalty[:n_price] = 0.0
    theta0 = np.zeros(x.shape[1])
    theta0[names.index("intercept")] = np.log(max(y.mean(), 1e-3))

    result = minimize(_objective, theta0, args=(x, y, cap, censored, penalty), jac=True,
                      method="L-BFGS-B", options={"maxiter": int(cfg["max_iter"])})
    if not result.success:
        logger.warning("Elasticity fit did not fully converge: %s", result.message)
    cov = _robust_covariance(result.x, x, y, cap, censored, penalty, float(cfg["hessian_step"]))

    se = np.sqrt(np.clip(np.diag(cov)[:n_price], 0.0, None))
    est = result.x[:n_price]
    z = float(cfg["ci_z"])
    seg = assign_segments(df).to_numpy()
    return pd.DataFrame({
        "segment": segments,
        "elasticity": est,
        "ci_lo": est - z * se,
        "ci_hi": est + z * se,
        "n_shows": [int((seg == s).sum()) for s in segments],
        "n_soldout": [int(censored[seg == s].sum()) for s in segments],
    })


def train_elasticity(save: bool = True, stage: str = "eval",
                     as_of: pd.Timestamp | None = None) -> dict[str, pd.DataFrame]:
    """
    Estimate segment elasticities and report how well they recover the simulator's.

    stage "eval" uses everything before the test period and writes the report CSVs;
    stage "live" uses every completed show before as_of (the feedback loop).
    The recovery table is produced by evaluation code that reads the hidden values;
    the estimates are computed before it runs and never depend on it.
    """
    from cinema_idss.evaluation.elasticity_recovery import recovery_table

    history = load_history()
    sample = before_test_period(history) if as_of is None else \
        history.loc[history["date"] < as_of].reset_index(drop=True)
    estimates = fit_elasticity(sample)
    bundle = {"estimates": estimates, "recovery": recovery_table(estimates),
              "trained_through": str(sample["date"].max().date()), "n_shows": len(sample)}
    if save:
        path = elasticity_path(stage)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, path)
        load_elasticity.cache_clear()
    if save and stage == "eval":
        results = reports_dir() / "results"
        results.mkdir(parents=True, exist_ok=True)
        estimates[["segment", "elasticity", "ci_lo", "ci_hi"]].to_csv(
            results / "elasticity_estimates.csv", index=False)
        bundle["recovery"].to_csv(results / "elasticity_recovery.csv", index=False)
    return bundle


@cache
def load_elasticity(stage: str = "live") -> dict[str, Any]:
    """Load once per process; the API calls this on every request."""
    path = elasticity_path(stage)
    if not path.exists():
        raise FileNotFoundError(f"No trained {stage} elasticity model at {path}. Run `make train`.")
    bundle: dict[str, Any] = joblib.load(path)
    return bundle


def get_elasticity_for_segment(segment: str, bundle: dict[str, Any] | None = None) -> float:
    """Point estimate for a segment; callers may pass a modified bundle for sensitivity runs."""
    estimates = (bundle or load_elasticity())["estimates"]
    match = estimates.loc[estimates["segment"] == segment, "elasticity"]
    if match.empty:
        raise ValueError(f"No elasticity estimate for segment '{segment}'")
    return float(match.iloc[0])
