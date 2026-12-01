"""Access to the simulated sales history the models learn from."""

from __future__ import annotations

import pandas as pd

from cinema_idss.config import data_dir, evaluation_config


def load_history() -> pd.DataFrame:
    """Public sales history; hidden ground truth lives in a separate file models never read."""
    df = pd.read_parquet(data_dir() / "generated" / "showtimes.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df


def split_periods(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Chronological split from config/evaluation.yaml, so no future rows leak into training."""
    cfg = evaluation_config()
    out: dict[str, pd.DataFrame] = {}
    for name in ("train", "validation", "test"):
        period = cfg[f"{name}_period"]
        mask = df["date"].between(pd.Timestamp(period["start"]), pd.Timestamp(period["end"]))
        out[name] = df.loc[mask].reset_index(drop=True)
    return out


def before_test_period(df: pd.DataFrame) -> pd.DataFrame:
    """Everything before the test period, so evaluation stays out-of-sample."""
    test_start = pd.Timestamp(evaluation_config()["test_period"]["start"])
    return df.loc[df["date"] < test_start].reset_index(drop=True)


def live_periods(df: pd.DataFrame, as_of: pd.Timestamp,
                 validation_weeks: int) -> dict[str, pd.DataFrame]:
    """
    Split for a live model: every completed show before as_of, with the most
    recent weeks held back for early stopping. Shows on or after as_of have not
    happened yet in the demo world and are never used.
    """
    valid_start = as_of - pd.Timedelta(weeks=validation_weeks)
    done = df.loc[df["date"] < as_of]
    return {
        "train": done.loc[done["date"] < valid_start].reset_index(drop=True),
        "validation": done.loc[done["date"] >= valid_start].reset_index(drop=True),
    }
