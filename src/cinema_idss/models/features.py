"""
Feature construction for the demand forecaster.

The forecaster only sees what a cinema manager could know before the show:
calendar, hall, film metadata, the film's recent turnout and the price.
Hidden simulator quantities are listed in FORBIDDEN_COLUMNS and enforced by
tests/test_no_leakage.py.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from cinema_idss.config import models_config, simulation_config

# Hidden ground truth or its proxies (CLAUDE.md leakage rule), plus raw vote_count,
# which may only enter through the rating_reliable boolean.
FORBIDDEN_COLUMNS: frozenset[str] = frozenset({
    "tmdb_popularity",
    "popularity",
    "film_appeal",
    "lambda_at_ref_price",
    "true_elasticity",
    "vote_count",
})

FORECASTER_FEATURES: list[str] = [
    "hall_type_encoded",
    "capacity",
    "day_of_week",
    "slot_hour",
    "month",
    "is_weekend",
    "is_ramadan",
    "is_eid_fitr",
    "is_eid_adha",
    "is_school_holiday",
    "week_of_run",
    "days_since_release",
    "origin_encoded",
    "genre_encoded",
    "runtime_minutes",
    "vote_average",
    "rating_reliable",
    "film_prev_week_tps",
    "price_relative_to_base",
    "is_promo_week",
]

_EVENT_FLAGS: dict[str, str] = {
    "is_ramadan": "ramadan",
    "is_eid_fitr": "eid_fitr",
    "is_eid_adha": "eid_adha",
    "is_school_holiday": "school_holiday",
}

_PASSTHROUGH: list[str] = [
    "capacity", "day_of_week", "slot_hour", "month", "week_of_run",
    "days_since_release", "runtime_minutes", "vote_average", "rating_reliable",
    "film_prev_week_tps", "is_promo_week",
]

# Price ratio p / reference_price at which forecasts are expressed for the optimizer.
REFERENCE_PRICE_RATIO = 1.0


def _encode(values: pd.Series, vocabulary: list[str]) -> pd.Series:
    """Map categories to fixed codes so saved models stay valid as data grows."""
    codes = {name: i for i, name in enumerate(vocabulary)}
    return values.astype(str).map(codes).fillna(-1).astype(int)


def _column(df: pd.DataFrame, name: str) -> pd.Series:
    """Missing optional inputs become NaN, which LightGBM handles natively."""
    if name in df.columns:
        return pd.to_numeric(df[name], errors="coerce").astype(float)
    return pd.Series(np.nan, index=df.index, dtype=float)


def build_features(df: pd.DataFrame, at_reference_price: bool = True) -> pd.DataFrame:
    """
    Turn raw showtime rows into the forecaster's feature matrix.

    With at_reference_price=True (the default, used for every forecast) the price
    feature is pinned to the reference price, so the prediction is the demand rate
    lambda the optimizer expects; the optimizer then applies the elasticity curve.
    Training and accuracy scoring pass False to use the price actually charged.
    """
    cats = models_config()["categories"]
    weekend_days = set(simulation_config()["weekend_days"])
    out = pd.DataFrame(index=df.index)

    out["hall_type_encoded"] = _encode(df["hall_type"], cats["hall_type"])
    out["origin_encoded"] = _encode(df.get("origin", pd.Series("", index=df.index)),
                                    cats["origin"])
    out["genre_encoded"] = _encode(df.get("genre", pd.Series("", index=df.index)),
                                   cats["genre"])

    for name in _PASSTHROUGH:
        out[name] = _column(df, name)

    # Derived from day_of_week, not copied, so what-if overrides stay consistent.
    out["is_weekend"] = out["day_of_week"].isin(weekend_days).astype(float)

    event = df.get("event", pd.Series("normal", index=df.index)).astype(str)
    for flag, label in _EVENT_FLAGS.items():
        out[flag] = (event == label).astype(float)

    if at_reference_price:
        out["price_relative_to_base"] = REFERENCE_PRICE_RATIO
        out["is_promo_week"] = 0.0
    else:
        out["price_relative_to_base"] = _column(df, "price_relative_to_base")

    return out[FORECASTER_FEATURES].reset_index(drop=True)
