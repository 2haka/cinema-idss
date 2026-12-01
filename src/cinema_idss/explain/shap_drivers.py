"""
SHAP-based feature drivers for the demand forecast.

Uses TreeExplainer to compute SHAP values per showtime, then
converts the top 4 raw feature contributions into plain-English phrases.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import pandas as pd
import shap

from cinema_idss.models.forecasting import TURNOUT_FEATURE, turnout_contribution

logger = logging.getLogger(__name__)

# Human-readable labels for each feature
_FEATURE_LABELS: dict[str, str] = {
    "hall_type_encoded":    "hall type",
    "capacity":             "hall capacity",
    "day_of_week":          "day of week",
    "slot_hour":            "time slot",
    "month":                "month",
    "is_weekend":           "weekend",
    "is_ramadan":           "Ramadan period",
    "is_eid_fitr":          "Eid al-Fitr",
    "is_eid_adha":          "Eid al-Adha",
    "is_school_holiday":    "school holiday",
    "week_of_run":          "week of run",
    "days_since_release":   "days since release",
    "origin_encoded":       "film origin",
    "genre_encoded":        "genre",
    "runtime_minutes":      "runtime",
    "film_prev_week_tps":   "last week's demand",
    "price_relative_to_base": "price vs base",
    "is_soldout_lag":       "recent sell-out",
    "is_promo_week":        "promotion week",
}

_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_SLOT_NAMES = {13: "13:00 afternoon", 16: "16:00 early evening",
               19: "19:00 prime time", 22: "22:00 late", 0: "00:30 midnight"}


@dataclass
class Driver:
    feature: str
    label: str
    shap_value: float
    direction: str    # "up" | "down"
    plain_english: str


def compute_shap_drivers(
    feature_row: pd.DataFrame,
    model_bundle: dict,
    top_n: int = 4,
) -> list[Driver]:
    """
    Compute SHAP values for a single feature row and return the top drivers.

    model_bundle: the forecaster bundle; only its 'lgbm' mean model is explained.
    """
    tree_features: list[str] = model_bundle["features"]
    explainer = shap.TreeExplainer(model_bundle["lgbm"])
    shap_values = explainer.shap_values(feature_row[tree_features])

    if isinstance(shap_values, list):
        shap_values = shap_values[0]
    if shap_values.ndim == 2:
        shap_values = shap_values[0]

    # Turnout is a fixed offset in the model, so SHAP cannot see it; add its exact
    # log-scale contribution so the explanation still names the film's recent demand.
    turnout = float(turnout_contribution(feature_row, model_bundle)[0])
    contributions = [*zip(tree_features, shap_values, strict=True), (TURNOUT_FEATURE, turnout)]
    pairs = sorted(
        contributions,
        key=lambda x: abs(x[1]),
        reverse=True,
    )[:top_n]

    row = feature_row.iloc[0].to_dict()
    drivers: list[Driver] = []
    for feat, sv in pairs:
        direction = "up" if sv > 0 else "down"
        label = _feature_to_plain(feat, row, sv)
        drivers.append(Driver(
            feature=feat,
            label=_FEATURE_LABELS.get(feat, feat),
            shap_value=float(sv),
            direction=direction,
            plain_english=label,
        ))
    return drivers


def _feature_to_plain(feat: str, row: dict, sv: float) -> str:
    """
    Convert a feature name and value to a plain-English phrase with direction.

    The forecaster has a log link, so a SHAP value s multiplies expected demand by
    exp(s): the phrase reports that change, e.g. s = 0.18 -> "+20%", s = 1.6 -> "x5.0".
    """
    effect = _effect(sv)

    if feat == "day_of_week":
        day = _DAY_NAMES[int(row.get("day_of_week", 0))]
        return f"{day} {effect}"
    if feat == "slot_hour":
        hour = int(row.get("slot_hour", 19))
        slot = _SLOT_NAMES.get(hour, f"{hour:02d}:00")
        return f"{slot} {effect}"
    if feat == "week_of_run":
        wk = int(row.get("week_of_run", 1))
        return f"{wk}{'st' if wk==1 else 'nd' if wk==2 else 'rd' if wk==3 else 'th'} week of run {effect}"
    if feat == "is_ramadan" and row.get("is_ramadan"):
        return f"Ramadan period {effect}"
    if feat == "is_eid_fitr" and row.get("is_eid_fitr"):
        return f"Eid al-Fitr {effect}"
    if feat == "is_eid_adha" and row.get("is_eid_adha"):
        return f"Eid al-Adha {effect}"
    if feat == "is_school_holiday" and row.get("is_school_holiday"):
        return f"School holiday {effect}"
    if feat == "is_weekend":
        return f"{'Weekend' if row.get('is_weekend') else 'Weekday'} {effect}"
    if feat == "film_prev_week_tps":
        tps = row.get("film_prev_week_tps", 0)
        if tps < 1:
            return f"No sales last week (new film) {effect}"
        return f"Film drew {tps:.0f} tickets per show last week {effect}"
    if feat == "price_relative_to_base":
        pr = row.get("price_relative_to_base", 1.0)
        return f"Price {pr:.0%} of base {effect}"

    label = _FEATURE_LABELS.get(feat, feat)
    return f"{label} {effect}"


def _effect(sv: float) -> str:
    """Multiplier for large increases ("x5.0"), percentage otherwise ("+20%", "-38%")."""
    factor = math.exp(sv)
    if factor >= 2:
        return f"×{factor:.1f}"
    pct = int(round(abs(factor - 1) * 100))
    sign = "+" if sv > 0 else "−"
    return f"{sign}{pct}%"
