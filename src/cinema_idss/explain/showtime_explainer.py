"""
One explanation per showtime, shared by the manager's "why this price" page and the
customer's seat price breakdown.

Both screens used to build their own explanation; the customer one used fixed
display numbers that the optimizer never saw. Routing both through the same
forecast, elasticity and price story means the two screens always tell the same
story, and every line traces back to a model output or a business rule.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import pandas as pd

from cinema_idss.explain.price_story import PriceStory, build_price_story
from cinema_idss.optimization.price_history import previous_day_price

logger = logging.getLogger(__name__)


@dataclass
class ShowtimeExplanation:
    """Model outputs behind one showtime's recommended price."""
    forecast: dict[str, float]
    elasticity: dict[str, float | str]
    story: PriceStory
    features: pd.DataFrame


def forecast_for_row(row: pd.Series) -> tuple[dict[str, float], pd.DataFrame]:
    """Live forecast (mean, P10, P90) and the feature row it came from."""
    from cinema_idss.models.features import build_features
    from cinema_idss.models.forecasting import load_forecaster, predict_demand

    features = build_features(pd.DataFrame([row]))
    mean, p10, p90 = predict_demand(features, load_forecaster())
    forecast = {
        "mean": round(float(mean[0]), 1),
        "p10": round(float(p10[0]), 1),
        "p90": round(float(p90[0]), 1),
    }
    return forecast, features


def elasticity_for_row(row: pd.Series) -> dict[str, float | str]:
    """Estimated elasticity of the showtime's segment with its 95% interval."""
    from cinema_idss.models.elasticity import (
        get_elasticity_for_segment,
        load_elasticity,
        segment_for_showtime,
    )

    show_date: date = row["date"] if hasattr(row["date"], "year") else row["date"].date()
    segment = segment_for_showtime(show_date, int(row["slot_hour"]), int(row["week_of_run"]))
    bundle = load_elasticity()
    estimates = bundle["estimates"]
    seg_row = estimates[estimates["segment"] == segment].iloc[0]
    return {
        "segment": segment,
        "value": round(get_elasticity_for_segment(segment, bundle), 3),
        "ci_lo": round(float(seg_row["ci_lo"]), 3),
        "ci_hi": round(float(seg_row["ci_hi"]), 3),
    }


def explain_showtime(row: pd.Series) -> ShowtimeExplanation:
    """Forecast, elasticity and the list -> sensitivity -> seats -> rules price story."""
    forecast, features = forecast_for_row(row)
    elasticity = elasticity_for_row(row)
    hall_type = str(row["hall_type"])
    story = build_price_story(
        hall_type=hall_type,
        seats=int(row["capacity"]),
        slot_hour=int(row["slot_hour"]),
        week_of_run=int(row["week_of_run"]),
        forecast=forecast["mean"],
        elasticity=float(elasticity["value"]),
        segment=str(elasticity["segment"]),
        previous_day_price=previous_day_price(str(row["showtime_id"]), hall_type),
    )
    return ShowtimeExplanation(forecast=forecast, elasticity=elasticity,
                               story=story, features=features)
