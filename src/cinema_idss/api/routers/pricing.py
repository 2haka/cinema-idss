"""
Pricing Planner router.

Returns showtime recommendations for a selected date and supports
the what-if analysis endpoint.
"""

from __future__ import annotations

import logging
from datetime import date, time

import pandas as pd
from fastapi import APIRouter, HTTPException, Query

from cinema_idss.api.schemas import (
    ShowtimeDetail,
    ShowtimeRecommendation,
    WhatIfRequest,
    WhatIfResponse,
)
from cinema_idss.config import data_dir, demo_today
from cinema_idss.explain.narrative import price_narrative
from cinema_idss.explain.price_story import build_price_story
from cinema_idss.explain.shap_drivers import compute_shap_drivers
from cinema_idss.knowledge.rules import load_rules
from cinema_idss.models.elasticity import (
    get_elasticity_for_segment,
    load_elasticity,
    segment_for_showtime,
)
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import load_forecaster, predict_demand
from cinema_idss.optimization.optimizer import optimize_price
from cinema_idss.optimization.price_history import previous_day_price
from cinema_idss.simulation.cinema import base_price as get_base_price
from cinema_idss.simulation.cinema import reference_price

logger = logging.getLogger(__name__)
router = APIRouter(tags=["pricing"])

@router.get("/pricing/date", response_model=list[ShowtimeRecommendation])
async def get_pricing_for_date(target_date: date | None = Query(default=None)):  # noqa: B008
    """Return pricing recommendations for every showtime on the given date (default: today)."""
    target_date = target_date or demo_today()
    df = _get_showtimes_for_date(target_date)
    if df.empty:
        raise HTTPException(404, f"No showtime data for {target_date}")

    forecaster = load_forecaster()
    elasticity_model = load_elasticity()
    rules = load_rules()

    features = build_features(df)
    mean_pred, p10_pred, p90_pred = predict_demand(features, forecaster)

    recs: list[ShowtimeRecommendation] = []
    for i, (_, row) in enumerate(df.iterrows()):
        hall_type = str(row["hall_type"])
        slot_hour = int(row["slot_hour"])
        week_of_run = int(row["week_of_run"])
        capacity = int(row["capacity"])
        slot_time = _str_to_time(str(row["slot"]))

        segment = segment_for_showtime(target_date, slot_hour, week_of_run)
        elas = get_elasticity_for_segment(segment, elasticity_model)
        lam = float(mean_pred[i])

        result = optimize_price(
            hall_type=hall_type,
            capacity=capacity,
            slot_hour=slot_hour,
            week_of_run=week_of_run,
            lambda_forecast=lam,
            elasticity_estimate=elas,
            previous_day_price=previous_day_price(str(row["showtime_id"]), hall_type),
            rules=rules,
        )

        bp = get_base_price(hall_type, slot_time)
        base_row = next((r for r in result.price_vs_revenue if int(r["price"]) == int(bp)), None)
        base_rev = base_row["exp_revenue"] if base_row else result.expected_revenue
        base_row["exp_tickets"] if base_row else result.expected_tickets
        conf_low = float(p10_pred[i])
        conf_high = float(p90_pred[i])

        recs.append(ShowtimeRecommendation(
            showtime_id=str(row["showtime_id"]),
            film_id=str(row["film_id"]),
            film_title=str(row["film_title"]),
            hall_id=str(row["hall_id"]),
            hall_type=hall_type,
            date=target_date,
            slot=str(row["slot"]),
            base_price=float(bp),
            recommended_price=result.recommended_price,
            expected_tickets=round(result.expected_tickets, 1),
            expected_occupancy=round(result.expected_occupancy, 3),
            expected_revenue=round(result.expected_revenue, 2),
            revenue_change=round(result.expected_revenue - base_rev, 2),
            confidence_low=round(conf_low, 1),
            confidence_high=round(conf_high, 1),
            status="pending",
            rule_binding=result.rule_trace.binding_rules,
            week_of_run=week_of_run,
            poster_path=_poster_path(str(row["film_id"])),
        ))

    return recs


@router.get("/pricing/showtime/{showtime_id}", response_model=ShowtimeDetail)
async def get_showtime_detail(showtime_id: str):
    """Return full detail for a specific showtime including SHAP drivers."""
    df = _load_all_data()
    row_df = df[df["showtime_id"] == showtime_id]
    if row_df.empty:
        raise HTTPException(404, f"Showtime {showtime_id} not found")

    row = row_df.iloc[0]
    hall_type = str(row["hall_type"])
    slot_hour = int(row["slot_hour"])
    week_of_run = int(row["week_of_run"])
    capacity = int(row["capacity"])
    slot_time = _str_to_time(str(row["slot"]))
    d = row["date"].date() if hasattr(row["date"], "date") else row["date"]

    forecaster = load_forecaster()
    elasticity_model = load_elasticity()
    rules = load_rules()

    features = build_features(row_df)
    mean_pred, p10_pred, p90_pred = predict_demand(features, forecaster)
    lam = float(mean_pred[0])

    segment = segment_for_showtime(d, slot_hour, week_of_run)
    elas = get_elasticity_for_segment(segment, elasticity_model)

    result = optimize_price(
        hall_type=hall_type,
        capacity=capacity,
        slot_hour=slot_hour,
        week_of_run=week_of_run,
        lambda_forecast=lam,
        elasticity_estimate=elas,
        previous_day_price=previous_day_price(str(row["showtime_id"]), hall_type),
        rules=rules,
    )

    drivers = compute_shap_drivers(features, forecaster)
    story = build_price_story(
        hall_type=hall_type, seats=capacity, slot_hour=slot_hour,
        week_of_run=week_of_run, forecast=lam, elasticity=elas, segment=segment,
        previous_day_price=previous_day_price(str(row["showtime_id"]), hall_type), rules=rules,
    )
    narrative = price_narrative(story, float(p10_pred[0]), float(p90_pred[0]))

    bp = get_base_price(hall_type, slot_time)
    rec = ShowtimeRecommendation(
        showtime_id=showtime_id,
        film_id=str(row["film_id"]),
        film_title=str(row["film_title"]),
        hall_id=str(row["hall_id"]),
        hall_type=hall_type,
        date=d,
        slot=str(row["slot"]),
        base_price=float(bp),
        recommended_price=result.recommended_price,
        expected_tickets=round(result.expected_tickets, 1),
        expected_occupancy=round(result.expected_occupancy, 3),
        expected_revenue=round(result.expected_revenue, 2),
        revenue_change=round(result.revenue_change_vs_base, 2),
        confidence_low=round(float(p10_pred[0]), 1),
        confidence_high=round(float(p90_pred[0]), 1),
        status="pending",
        rule_binding=story.binding_rules,
        week_of_run=week_of_run,
        poster_path=_poster_path(str(row["film_id"])),
    )

    return ShowtimeDetail(
        recommendation=rec,
        narrative=narrative,
        shap_drivers=[{"feature": d.feature, "label": d.label,
                       "shap_value": d.shap_value, "plain_english": d.plain_english}
                      for d in drivers],
        revenue_curve=result.price_vs_revenue,
        rule_trace=result.rule_trace.to_dict(),
    )


@router.post("/pricing/whatif", response_model=WhatIfResponse)
async def what_if(req: WhatIfRequest):
    """Recompute expected demand and revenue for a modified scenario."""
    df = _load_all_data()
    row_df = df[df["showtime_id"] == req.showtime_id]
    if row_df.empty:
        raise HTTPException(404, f"Showtime {req.showtime_id} not found")

    row = row_df.iloc[0].copy()
    # Apply overrides
    if req.day_of_week is not None:
        row["day_of_week"] = req.day_of_week
    if req.slot_hour is not None:
        row["slot_hour"] = req.slot_hour
    if req.hall_type is not None:
        row["hall_type"] = req.hall_type

    modified_df = row_df.copy()
    for col, val in [("day_of_week", req.day_of_week), ("slot_hour", req.slot_hour),
                     ("hall_type", req.hall_type)]:
        if val is not None:
            modified_df[col] = val

    forecaster = load_forecaster()
    elasticity_model = load_elasticity()
    rules = load_rules()
    features = build_features(modified_df)
    mean_pred, _, _ = predict_demand(features, forecaster)
    lam = float(mean_pred[0])

    slot_hour = int(req.slot_hour or row["slot_hour"])
    hall_type = str(req.hall_type or row["hall_type"])
    d_date = row["date"].date() if hasattr(row["date"], "date") else row["date"]
    segment = segment_for_showtime(d_date, slot_hour, int(row["week_of_run"]))
    elas = get_elasticity_for_segment(segment, elasticity_model)
    capacity = int(row["capacity"])
    week_of_run = int(row["week_of_run"])

    if req.price is not None:
        from cinema_idss.simulation.demand import expected_tickets_exact
        ref_p = reference_price(hall_type)
        exp_tix = expected_tickets_exact(lam, req.price, ref_p, elas, capacity)
        exp_rev = req.price * exp_tix
        exp_occ = exp_tix / capacity if capacity > 0 else 0.0
    else:
        result = optimize_price(
            hall_type=hall_type,
            capacity=capacity,
            slot_hour=slot_hour,
            week_of_run=week_of_run,
            lambda_forecast=lam,
            elasticity_estimate=elas,
            previous_day_price=previous_day_price(str(row["showtime_id"]), hall_type),
            rules=rules,
        )
        exp_tix = result.expected_tickets
        exp_rev = result.expected_revenue
        exp_occ = result.expected_occupancy

    return WhatIfResponse(
        expected_tickets=round(exp_tix, 1),
        expected_occupancy=round(exp_occ, 3),
        expected_revenue=round(exp_rev, 2),
        narrative=f"At SAR {req.price or 'recommended'}: {exp_tix:.0f} tickets ({exp_occ:.0%} occupancy), SAR {exp_rev:,.0f} revenue.",
    )


_cached_data: pd.DataFrame | None = None


def _load_all_data() -> pd.DataFrame:
    global _cached_data
    if _cached_data is None:
        path = data_dir() / "generated" / "showtimes.parquet"
        _cached_data = pd.read_parquet(path)
        _cached_data["date"] = pd.to_datetime(_cached_data["date"])
    return _cached_data


def _get_showtimes_for_date(d: date) -> pd.DataFrame:
    df = _load_all_data()
    return df[df["date"] == pd.Timestamp(d)].copy()


def _str_to_time(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _poster_path(film_id: str) -> str | None:
    poster_dir = data_dir() / "calibration" / "films" / "posters"
    for ext in [".jpg", ".png"]:
        p = poster_dir / f"{film_id}{ext}"
        if p.exists():
            return f"/posters/{film_id}{ext}"
    return None
