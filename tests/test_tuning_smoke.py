"""End-to-end smoke test of the tuning step, which otherwise only runs in `make train`."""

import json

import pandas as pd

from cinema_idss.models import tuning


def test_tuning_writes_params_and_timestamp_free_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(tuning, "models_dir", lambda: tmp_path / "models")
    monkeypatch.setattr(tuning, "reports_dir", lambda: tmp_path / "reports")

    best = tuning.tune_forecaster(n_trials=1)

    assert json.loads((tmp_path / "models" / tuning.TUNED_PARAMS_FILE).read_text()) == best
    trial_log = pd.read_csv(tmp_path / "reports" / "results" / "tuning_trials.csv")
    assert len(trial_log) == 1
    assert not any(c.startswith(("datetime", "duration")) for c in trial_log.columns)
    summary = pd.read_csv(tmp_path / "reports" / "results" / "tuning_summary.csv")
    assert summary["n_trials"].tolist() == [1, 1]
