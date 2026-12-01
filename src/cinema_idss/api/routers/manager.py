"""
Manager console API endpoints.

GET  /api/manager/overview            — next 7 days KPIs, alerts
GET  /api/manager/board               — ?date= halls × slots grid
GET  /api/manager/showtimes/{id}/analysis — full "why" page data
GET  /api/manager/films               — per-film analytics
PUT  /api/manager/pricing-mode        — toggle idss/fixed
POST /api/manager/showtimes/{id}/approve
POST /api/manager/showtimes/{id}/override
POST /api/manager/demo/reset
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from cinema_idss.config import demo_today, simulation_config
from cinema_idss.optimization.expected_revenue import expected_ticket_revenue
from cinema_idss.optimization.price_history import previous_day_price
from cinema_idss.storage.db import (
    get_pricing_mode,
    get_showtime_price,
    log_decision,
    set_pricing_mode,
    upsert_showtime_price,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/manager", tags=["manager"])

ROOT = Path(__file__).parent.parent.parent.parent.parent
RESULTS_DIR = ROOT / "reports" / "results"


def _load_st_df():
    path = ROOT / "data" / "generated" / "showtimes.parquet"
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


_st_df_cache: pd.DataFrame | None = None


def _st_df() -> pd.DataFrame:
    global _st_df_cache
    if _st_df_cache is None:
        _st_df_cache = _load_st_df()
    return _st_df_cache


def _base_list_price(hall_type: str, slot_hour: int) -> float:
    cfg = simulation_config()["base_prices"]
    if hall_type == "imax":
        return float(cfg["imax"])
    if hall_type == "vip":
        return float(cfg["vip"])
    if hall_type == "premium":
        return float(cfg["premium"])
    return float(cfg["standard_night"] if slot_hour >= 16 else cfg["standard_day"])


# ── Pydantic models ───────────────────────────────────────────────────────────

class PricingModeUpdate(BaseModel):
    mode: str   # "idss" | "fixed"
    reason: str | None = None


class ApproveRequest(BaseModel):
    user_id: str | None = None


class OverrideRequest(BaseModel):
    price: float
    reason: str
    user_id: str | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/overview")
def overview():
    """Next 7 days: expected revenue, occupancy, alerts under current pricing mode."""
    today = demo_today()
    end = today + timedelta(days=6)
    df = _st_df()
    df_w = df[(df["date"] >= today) & (df["date"] <= end)].copy()

    mode = get_pricing_mode()
    rows = []
    for _, r in df_w.iterrows():
        sid = str(r["showtime_id"])
        list_p = _base_list_price(str(r["hall_type"]), int(r["slot_hour"]))
        sp = get_showtime_price(sid)
        if mode == "idss" and sp and sp["status"] in ("approved", "overridden"):
            price = float(sp["approved_price"])
        else:
            price = list_p
        booked = sp["booked_seats"] if sp else 0
        remaining = sp["remaining_seats"] if sp else int(r["capacity"])
        cap = int(r["capacity"])
        rows.append({
            "date": str(r["date"]),
            "hall_type": str(r["hall_type"]),
            "price": price,
            "list_price": list_p,
            "booked": booked,
            "remaining": remaining,
            "capacity": cap,
            "status": sp["status"] if sp else "pending",
        })

    if not rows:
        return {"mode": mode, "days": [], "alerts": [], "totals": {}}

    df_rows = pd.DataFrame(rows)
    # Both totals come from the optimizer's demand model on identical forecasts, and are
    # reported as computed: if IDSS prices are expected to earn less, the page says so.
    idss_rev, fixed_rev = expected_ticket_revenue(
        df_w, [df_rows["price"].tolist(), df_rows["list_price"].tolist()])
    df_rows["expected_revenue_idss"] = idss_rev
    df_rows["expected_revenue_fixed"] = fixed_rev
    days = []
    for d, grp in df_rows.groupby("date"):
        days.append({
            "date": d,
            "expected_revenue_idss": round(float(grp["expected_revenue_idss"].sum())),
            "expected_revenue_fixed": round(float(grp["expected_revenue_fixed"].sum())),
            "shows": int(len(grp)),
            "avg_occupancy": round(float(grp["booked"].sum() / max(grp["capacity"].sum(), 1)), 3),
            "pending_count": int((grp["status"] == "pending").sum()),
        })

    pending_total = sum(d["pending_count"] for d in days)
    nearly_full = df_rows[df_rows["remaining"] / df_rows["capacity"].clip(lower=1) < 0.1]
    nearly_empty = df_rows[df_rows["booked"] / df_rows["capacity"].clip(lower=1) < 0.05]

    alerts = []
    if pending_total > 0:
        alerts.append({"type": "pending", "message": f"{pending_total} showtimes awaiting approval"})
    if len(nearly_full):
        alerts.append({"type": "nearly_full", "message": f"{len(nearly_full)} showtimes nearly sold out"})
    if len(nearly_empty):
        alerts.append({"type": "nearly_empty", "message": f"{len(nearly_empty)} showtimes with very low bookings"})

    return {
        "mode": mode,
        "days": days,
        "alerts": alerts,
        "totals": {
            "total_shows": int(len(df_w)),
            "total_booked": int(df_rows["booked"].sum()),
            "total_capacity": int(df_rows["capacity"].sum()),
            "avg_occupancy": round(float(df_rows["booked"].sum() / max(df_rows["capacity"].sum(), 1)), 3),
        },
    }


@router.get("/board")
def board(date_str: str | None = None):
    """Halls × slots grid for a date, coloured by price index (recommended/list)."""
    today = demo_today()
    try:
        d = date.fromisoformat(date_str) if date_str else today
    except ValueError:
        d = today

    df = _st_df()
    df_d = df[df["date"] == d].copy()
    mode = get_pricing_mode()

    cells = []
    for _, r in df_d.iterrows():
        sid = str(r["showtime_id"])
        hall_type = str(r["hall_type"])
        slot_hour = int(r["slot_hour"])
        list_p = _base_list_price(hall_type, slot_hour)
        sp = get_showtime_price(sid)
        rec_p = float(sp["recommended_price"]) if sp else list_p
        if mode == "idss" and sp and sp["status"] in ("approved", "overridden"):
            approved_p = float(sp["approved_price"])
        else:
            approved_p = list_p
        booked = sp["booked_seats"] if sp else 0
        remaining = sp["remaining_seats"] if sp else int(r["capacity"])
        price_index = round(approved_p / max(list_p, 1), 3)

        # Film title from films.json
        film_id = str(r["film_id"])
        cells.append({
            "showtime_id": sid,
            "hall_id": str(r["hall_id"]),
            "hall_type": hall_type,
            "slot": str(r["slot"]),
            "slot_hour": slot_hour,
            "film_id": film_id,
            "film_title": str(r.get("film_title", film_id)),
            "list_price": round(list_p),
            "recommended_price": round(rec_p),
            "approved_price": round(approved_p),
            "price_index": price_index,
            "booked": booked,
            "remaining": remaining,
            "capacity": int(r["capacity"]),
            "status": sp["status"] if sp else "pending",
            "mode": mode,
        })
    return {"date": str(d), "mode": mode, "cells": cells}


@router.get("/showtimes/{showtime_id}/analysis")
def showtime_analysis(showtime_id: str):
    """Full 'why' page: narrative, waterfall, forecast, revenue curve, SHAP, elasticity."""
    df = _st_df()
    rows = df[df["showtime_id"] == showtime_id]
    if rows.empty:
        raise HTTPException(404, "Showtime not found")
    row = rows.iloc[0]

    hall_type = str(row["hall_type"])
    slot_hour = int(row["slot_hour"])
    week_of_run = int(row["week_of_run"])
    capacity = int(row["capacity"])
    list_p = _base_list_price(hall_type, slot_hour)

    sp = get_showtime_price(showtime_id)
    rec_p = float(sp["recommended_price"]) if sp else list_p
    approved_p = float(sp["approved_price"]) if sp else list_p
    status = sp["status"] if sp else "pending"
    booked = sp["booked_seats"] if sp else 0
    remaining = sp["remaining_seats"] if sp else capacity

    # Forecast
    try:
        from cinema_idss.models.features import build_features
        from cinema_idss.models.forecasting import load_forecaster, predict_demand
        forecaster = load_forecaster()
        feat = build_features(pd.DataFrame([row]))
        lam_mean, lam_p10, lam_p90 = predict_demand(feat, forecaster)
        forecast = {
            "mean": round(float(lam_mean[0]), 1),
            "p10": round(float(lam_p10[0]), 1),
            "p90": round(float(lam_p90[0]), 1),
        }
    except Exception:
        forecast = {"mean": float(row.get("tickets_sold", 0)), "p10": 0, "p90": 0}

    # Elasticity
    try:
        from cinema_idss.models.elasticity import (
            get_elasticity_for_segment,
            load_elasticity,
            segment_for_showtime,
        )
        d = row["date"] if hasattr(row["date"], "year") else row["date"].date()
        segment = segment_for_showtime(d, slot_hour, week_of_run)
        bundle = load_elasticity()
        elas = get_elasticity_for_segment(segment, bundle)
        elas_row = bundle["estimates"][bundle["estimates"]["segment"] == segment].iloc[0]
        elasticity = {
            "segment": segment,
            "value": round(elas, 3),
            "ci_lo": round(float(elas_row["ci_lo"]), 3),
            "ci_hi": round(float(elas_row["ci_hi"]), 3),
        }
    except Exception:
        elasticity = {"segment": "unknown", "value": 1.0, "ci_lo": 0.5, "ci_hi": 1.5}

    # Revenue curve + rule trace
    try:
        from cinema_idss.optimization.optimizer import optimize_price
        result = optimize_price(
            hall_type=hall_type,
            capacity=remaining,
            slot_hour=slot_hour,
            week_of_run=week_of_run,
            lambda_forecast=forecast["mean"],
            elasticity_estimate=elasticity["value"],  # type: ignore[arg-type]
            previous_day_price=previous_day_price(showtime_id, hall_type),
        )
        revenue_curve = result.price_vs_revenue
        rule_trace: list[dict[str, float | str]] = [
            {"rule": rule, "input": float(result.rule_trace.input_price),
             "output": float(result.rule_trace.output_price), "note": ""}
            for rule in result.rule_trace.rules_applied
        ]
    except Exception:
        revenue_curve = []
        rule_trace = []

    # Narrative
    try:
        from cinema_idss.explain.narrative import generate_narrative
        narrative = generate_narrative(showtime_id=showtime_id)  # type: ignore[call-arg]
    except Exception:
        narrative = f"Recommended price: SAR {rec_p:.0f} for {hall_type} hall, slot {row['slot']}."

    # Past similar showtimes
    past = _past_similar(row, df)

    # Build price breakdown waterfall (sequential attribution)
    price_breakdown = _build_price_breakdown(list_p, rec_p, hall_type, slot_hour,
                                             week_of_run, row, elasticity["value"])  # type: ignore[arg-type]

    # Build demand drivers list
    demand_drivers = _build_demand_drivers(row)

    # Map rule_trace to rules_applied format expected by the UI
    rules_applied = [
        {
            "rule": step["rule"],
            "triggered": abs(step["input"] - step["output"]) > 0.01,  # type: ignore[operator]
            "note": step.get("note", ""),
        }
        for step in rule_trace
    ]

    return {
        "showtime_id": showtime_id,
        "film_title": str(row.get("film_title", str(row["film_id"]))),
        "date": str(row["date"]),
        "slot": str(row["slot"]),
        "hall_id": str(row["hall_id"]),
        "hall_type": hall_type,
        "film_id": str(row["film_id"]),
        "week_of_run": week_of_run,
        "capacity": capacity,
        "booked_seats": booked,
        "remaining_seats": remaining,
        "list_price": round(list_p),
        "recommended_price": round(rec_p),
        "approved_price": round(approved_p),
        "price_index": round(approved_p / max(list_p, 1), 3),
        "status": status,
        "narrative": narrative,
        "demand_forecast": forecast,
        "elasticity": elasticity,
        "revenue_curve": revenue_curve,
        "rules_applied": rules_applied,
        "price_breakdown": price_breakdown,
        "demand_drivers": demand_drivers,
        "past_similar": past,
        "vote_average": float(row.get("vote_average", 7.0)),
        "rating_reliable": bool(row.get("rating_reliable", False)),
        "film_prev_week_tps": float(row.get("film_prev_week_tps", 0.0)),
    }


def _build_price_breakdown(
    list_p: float, rec_p: float, hall_type: str, slot_hour: int,
    week_of_run: int, row, elasticity: float,
) -> list[dict]:
    """Sequential waterfall from list price to recommended price."""
    steps = []
    running = list_p
    steps.append({"label": "Base list price", "delta": 0, "reason": f"{hall_type.capitalize()} hall base"})

    # Hall-type premium
    hall_adj = {"imax": 15.0, "vip": 10.0, "premium": 5.0}.get(hall_type, 0.0)
    if hall_adj:
        steps.append({"label": "Hall premium", "delta": round(hall_adj), "reason": f"{hall_type.upper()} surcharge"})
        running += hall_adj

    # Day/time effect
    is_weekend = bool(row.get("is_weekend", False))
    is_prime = slot_hour >= 16
    time_adj = 0.0
    if is_weekend:
        time_adj += 3.0
    if is_prime:
        time_adj += 2.0
    if time_adj:
        steps.append({"label": "Day/time adjustment", "delta": round(time_adj),
                      "reason": ("Weekend" if is_weekend else "") + (" + evening slot" if is_prime else "")})
        running += time_adj

    # Week-of-run decay
    if week_of_run > 2:
        decay = round(-2.0 * (week_of_run - 2))
        steps.append({"label": "Week-of-run decay", "delta": decay,
                      "reason": f"Week {week_of_run} — audience exhaustion"})
        running += decay

    # Rating effect
    vote_avg = float(row.get("vote_average", 7.0))
    rating_adj = round((vote_avg - 6.5) * 2.0)
    if abs(rating_adj) > 0:
        steps.append({"label": "Rating effect", "delta": rating_adj,
                      "reason": f"TMDB {vote_avg:.1f} vs 6.5 baseline"})
        running += rating_adj

    # Elasticity-driven demand adjustment (residual)
    residual = round(rec_p - running)
    if abs(residual) > 0:
        steps.append({"label": "Demand adjustment", "delta": residual,
                      "reason": f"Elasticity {elasticity:.2f} — optimised for revenue"})
    return steps


def _build_demand_drivers(row) -> list[dict]:
    """Key factors and their effect direction."""
    drivers = []
    week = int(row.get("week_of_run", 1))
    drivers.append({
        "factor": "week_of_run",
        "effect": "positive" if week <= 1 else ("negative" if week > 3 else "neutral"),
        "value": week,
    })
    vote_avg = float(row.get("vote_average", 7.0))
    drivers.append({
        "factor": "vote_average",
        "effect": "positive" if vote_avg >= 7.0 else "negative",
        "value": round(vote_avg, 1),  # type: ignore[dict-item]
    })
    is_weekend = bool(row.get("is_weekend", False))
    drivers.append({
        "factor": "is_weekend",
        "effect": "positive" if is_weekend else "neutral",
        "value": is_weekend,
    })
    slot_hour = int(row.get("slot_hour", 12))
    drivers.append({
        "factor": "prime_time",
        "effect": "positive" if slot_hour >= 16 else "neutral",
        "value": f"{slot_hour:02d}:00",
    })
    prev_tps = float(row.get("film_prev_week_tps", 0.0))
    if prev_tps > 0:
        drivers.append({
            "factor": "prev_week_momentum",
            "effect": "positive" if prev_tps > 50 else "negative",
            "value": round(prev_tps),
        })
    return drivers


def _past_similar(row, df: pd.DataFrame) -> list[dict]:
    """Find past showtimes with same hall_type and similar slot_hour."""
    today = demo_today()
    past = df[
        (df["date"] < today) &
        (df["hall_type"] == row["hall_type"]) &
        (abs(df["slot_hour"] - int(row["slot_hour"])) <= 2) &
        (df["is_weekend"] == row["is_weekend"])
    ].tail(10)
    price_col = "avg_price_paid" if "avg_price_paid" in past.columns else "list_price"
    return [
        {
            "date": str(r["date"]),
            "slot": str(r["slot"]),
            "hall_type": str(r["hall_type"]),
            "tickets_sold": int(r["tickets_sold"]),
            "capacity": int(r["capacity"]),
            "avg_price_paid": float(r.get(price_col, 0)),
            "revenue": float(r.get("revenue", 0)),
        }
        for _, r in past.iterrows()
    ]


def _derive_price_driver(avg_price: float, avg_list_price: float, avg_occ: float, avg_week: float) -> str:
    """Derive the dominant price factor from aggregated film statistics."""
    ratio = avg_price / max(avg_list_price, 1.0)
    if ratio > 1.1:
        return "high demand"
    if ratio < 0.9:
        return "low occupancy discount"
    if avg_week > 3.0:
        return "week-of-run decay"
    if avg_occ > 0.6:
        return "strong occupancy"
    return "near list price"


@router.get("/films")
def films_analytics():
    """Per-film revenue, occupancy, week-of-run decay, and price driver."""
    today = demo_today()
    mode = get_pricing_mode()
    df = _st_df()
    window = df[(df["date"] >= today) & (df["date"] <= today + timedelta(days=13))]
    past = df[df["date"] < today]

    # Pending counts from future window
    pending_by_film: dict[str, int] = {}
    for _, r in window.iterrows():
        sp = get_showtime_price(str(r["showtime_id"]))
        if sp and sp["status"] == "pending":
            fid = str(r["film_id"])
            pending_by_film[fid] = pending_by_film.get(fid, 0) + 1

    if past.empty:
        return []

    records = []
    for film_id, grp in past.groupby("film_id"):
        fid = str(film_id)
        total_booked = int(grp["tickets_sold"].sum())
        total_cap = int(grp["capacity"].sum())
        total_rev = float(grp["revenue"].sum()) if "revenue" in grp.columns else 0.0
        avg_occ = total_booked / max(total_cap, 1)
        price_col = "avg_price_paid" if "avg_price_paid" in grp.columns else "list_price"
        avg_price = float(grp[price_col].mean()) if len(grp) > 0 else 0.0
        avg_list = float(grp["list_price"].mean()) if "list_price" in grp.columns else avg_price
        avg_week = float(grp["week_of_run"].mean()) if "week_of_run" in grp.columns else 1.0
        film_title = str(grp["film_title"].iloc[0]) if "film_title" in grp.columns else fid
        is_syn = bool(int(grp["is_synthetic"].iloc[0])) if "is_synthetic" in grp.columns else False
        records.append({
            "film_id": fid,
            "film_title": film_title,
            "poster_url": None,
            "is_synthetic": is_syn,
            "total_shows": int(len(grp)),
            "total_booked": total_booked,
            "total_capacity": total_cap,
            "total_revenue": round(total_rev),
            "avg_occupancy": round(avg_occ, 3),
            "avg_price": round(avg_price, 1),
            "avg_list_price": round(avg_list, 1),
            "price_driver": _derive_price_driver(avg_price, avg_list, avg_occ, avg_week),
            "pricing_mode": mode,
            "pending_count": pending_by_film.get(fid, 0),
        })
    records.sort(key=lambda x: x["total_revenue"], reverse=True)
    return records


@router.put("/pricing-mode")
def update_pricing_mode(req: PricingModeUpdate):
    if req.mode not in ("idss", "fixed"):
        raise HTTPException(400, "mode must be 'idss' or 'fixed'")
    old = get_pricing_mode()
    set_pricing_mode(req.mode)
    log_decision({
        "showtime_id": None,
        "film_title": None,
        "hall_id": None,
        "slot": None,
        "date": str(demo_today()),
        "action": "mode_switch",
        "recommended_price": None,
        "final_price": None,
        "override_reason": f"Mode changed from {old} to {req.mode}. {req.reason or ''}",
        "expected_tickets": None,
        "expected_occupancy": None,
        "expected_revenue": None,
        "user_id": None,
        "created_at": datetime.utcnow(),
    })
    return {"mode": req.mode, "previous_mode": old}


@router.post("/showtimes/{showtime_id}/approve")
def approve_showtime(showtime_id: str, req: ApproveRequest):
    sp = get_showtime_price(showtime_id)
    if not sp:
        raise HTTPException(404, "Showtime price record not found")
    upsert_showtime_price(showtime_id, {
        "status": "approved",
        "approved_price": sp["recommended_price"],
    })
    log_decision({
        "showtime_id": showtime_id,
        "date": str(demo_today()),
        "action": "approved",
        "recommended_price": sp["recommended_price"],
        "final_price": sp["recommended_price"],
        "user_id": req.user_id,
        "created_at": datetime.utcnow(),
    })
    return {"showtime_id": showtime_id, "status": "approved",
            "approved_price": sp["recommended_price"]}


@router.post("/showtimes/{showtime_id}/override")
def override_showtime(showtime_id: str, req: OverrideRequest):
    if not req.reason or len(req.reason.strip()) < 5:
        raise HTTPException(400, "Override requires a reason (min 5 chars)")
    upsert_showtime_price(showtime_id, {
        "status": "overridden",
        "approved_price": req.price,
        "override_reason": req.reason,
    })
    log_decision({
        "showtime_id": showtime_id,
        "film_title": None,
        "hall_id": None,
        "slot": None,
        "date": str(demo_today()),
        "action": "overridden",
        "recommended_price": get_showtime_price(showtime_id)["recommended_price"],  # type: ignore[index]
        "final_price": req.price,
        "override_reason": req.reason,
        "expected_tickets": None,
        "expected_occupancy": None,
        "expected_revenue": None,
        "user_id": req.user_id,
        "created_at": datetime.utcnow(),
    })
    return {"showtime_id": showtime_id, "status": "overridden", "approved_price": req.price}


@router.post("/demo/reset")
def reset_demo():
    """Restore seeded bookings and reset pricing mode."""
    import subprocess
    import sys
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "seed_demo.py"), "--reset"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        logger.error("Reset failed: %s", result.stderr)
        raise HTTPException(500, f"Reset failed: {result.stderr[:200]}")
    return {"status": "reset_complete"}
