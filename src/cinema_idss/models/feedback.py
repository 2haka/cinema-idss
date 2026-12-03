"""
Feedback loop (proposal objective 06): retrain the live models on new completed shows.

Every showtime that has happened since the live model was last trained carries the
price the manager actually charged and the tickets it actually sold. Retraining
adds those rows. To show the gain honestly, the old model and a candidate trained
only on data before a recent holdout window are both scored on that window; the
deployed model is then refit on everything up to today.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

import pandas as pd

from cinema_idss.config import demo_today, models_config, reports_dir
from cinema_idss.models.baselines import accuracy
from cinema_idss.models.elasticity import load_elasticity, train_elasticity
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import (
    TARGET,
    fit_forecaster,
    load_forecaster,
    predict_mean,
    train_live_forecaster,
)
from cinema_idss.models.history import live_periods, load_history

logger = logging.getLogger(__name__)

FEEDBACK_LOG = "feedback_log.csv"


def _score(bundle: dict[str, Any], shows: pd.DataFrame) -> dict[str, float]:
    features = build_features(shows, at_reference_price=False)
    return accuracy(shows[TARGET].to_numpy(dtype=float), predict_mean(bundle["lgbm"], features))


def _ci_width(bundle: dict[str, Any]) -> float:
    est = bundle["estimates"]
    return float((est["ci_hi"] - est["ci_lo"]).mean())


def model_status() -> dict[str, Any]:
    """What the live models know, for the manager console."""
    forecaster = load_forecaster("live")
    elasticity = load_elasticity("live")
    log_path = reports_dir() / "results" / FEEDBACK_LOG
    history = pd.read_csv(log_path).to_dict(orient="records") if log_path.exists() else []
    return {
        "forecaster_trained_through": forecaster["trained_through"],
        "forecaster_training_shows": int(forecaster["n_train"]),
        "elasticity_trained_through": elasticity["trained_through"],
        "elasticity_mean_ci_width": round(_ci_width(elasticity), 3),
        "today": demo_today().isoformat(),
        "retrain_history": history,
    }


def retrain_with_feedback(as_of: date | None = None, seed: int = 42) -> dict[str, Any]:
    """Add every show completed before as_of (default: demo today) and refit both models."""
    cfg = models_config()["live"]
    cutoff = pd.Timestamp(as_of or demo_today())
    holdout_start = cutoff - pd.Timedelta(weeks=int(cfg["feedback_holdout_weeks"]))
    history = load_history()
    holdout = history[(history["date"] >= holdout_start) & (history["date"] < cutoff)]

    before = load_forecaster("live")
    before_elasticity = load_elasticity("live")
    seen_until = pd.Timestamp(before["trained_through"])
    new_shows = int(((history["date"] > seen_until) & (history["date"] < cutoff)).sum())
    if new_shows == 0:
        return {"new_shows_added": 0, "retrained": False,
                "message": f"The live model already includes every show before {cutoff.date()}."}

    candidate_split = live_periods(history, holdout_start, int(cfg["validation_weeks"]))
    candidate = fit_forecaster(candidate_split["train"], candidate_split["validation"], seed)
    before_acc, after_acc = _score(before, holdout), _score(candidate, holdout)

    deployed = train_live_forecaster(cutoff, save=True, seed=seed)
    after_elasticity = train_elasticity(save=True, stage="live", as_of=cutoff)
    row = {
        "retrained_at": datetime.now().isoformat(timespec="seconds"),
        "retrained": True,
        # False when the old model had already trained on part of the holdout weeks,
        # which flatters its "before" score.
        "holdout_unseen_by_old_model": bool(seen_until < holdout_start),
        "previous_data_through": before["trained_through"],
        "new_data_through": deployed["trained_through"],
        "new_shows_added": new_shows,
        "holdout": f"{holdout_start.date()} to {(cutoff - pd.Timedelta(days=1)).date()}",
        "holdout_shows": len(holdout),
        **{f"before_{k}": round(v, 4) for k, v in before_acc.items()},
        **{f"after_{k}": round(v, 4) for k, v in after_acc.items()},
        "elasticity_ci_width_before": round(_ci_width(before_elasticity), 4),
        "elasticity_ci_width_after": round(_ci_width(after_elasticity), 4),
    }
    log_path = reports_dir() / "results" / FEEDBACK_LOG
    log_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([row]).to_csv(log_path, mode="a", header=not log_path.exists(), index=False)
    logger.info("Feedback retrain: +%d shows; holdout WAPE %.3f -> %.3f, bias %+.1f%% -> %+.1f%%",
                new_shows, before_acc["wape"], after_acc["wape"],
                before_acc["bias"] * 100, after_acc["bias"] * 100)
    return row
