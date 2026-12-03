"""Tuning folds must never look ahead; a retrain with nothing new must not run."""

import pandas as pd
import pytest

import cinema_idss.models.feedback as fb
from cinema_idss.models.tuning import time_series_folds


def test_folds_fit_before_they_stop_and_stop_before_they_score() -> None:
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    folds = time_series_folds(pd.DataFrame({"date": dates}))
    assert len(folds) == 6
    for fit_df, stop_df, score_df in folds:
        assert fit_df["date"].max() < stop_df["date"].min()
        assert stop_df["date"].max() < score_df["date"].min()


def test_retrain_without_new_shows_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    history = pd.DataFrame({"date": pd.to_datetime(["2026-12-01", "2026-12-04"])})
    monkeypatch.setattr(fb, "load_history", lambda: history)
    monkeypatch.setattr(fb, "load_forecaster", lambda stage: {"trained_through": "2026-12-05"})
    monkeypatch.setattr(fb, "load_elasticity", lambda stage: {})
    result = fb.retrain_with_feedback(as_of=pd.Timestamp("2026-12-06").date())
    assert result["retrained"] is False
    assert result["new_shows_added"] == 0
