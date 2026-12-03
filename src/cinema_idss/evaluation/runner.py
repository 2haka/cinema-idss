"""
Policy simulation over the held-out test period (Apr-Jun 2026).

Every policy prices the same showtimes and faces the same hidden demand draws
(common random numbers, seeded per showtime with a stable hash), so revenue
differences come from prices alone and every run is reproducible.
"""

from __future__ import annotations

import logging
import zlib
from datetime import date, time
from typing import Any

import numpy as np
import pandas as pd

from cinema_idss.config import data_dir, evaluation_config, reports_dir, simulation_config
from cinema_idss.evaluation.policies import price_optimized, price_p0, price_p1, price_p2
from cinema_idss.knowledge.rules import BusinessRules, load_rules
from cinema_idss.models.elasticity import (
    get_elasticity_for_segment,
    load_elasticity,
    segment_for_showtime,
)
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import load_forecaster, predict_demand
from cinema_idss.simulation.calendar import is_thursday_night_slot, is_weekend
from cinema_idss.simulation.cinema import base_price, reference_price
from cinema_idss.simulation.demand import tickets_sold

logger = logging.getLogger(__name__)

POLICIES: tuple[str, ...] = ("P0", "P1", "P2", "P3", "P4")
_RESULT_COLUMNS = ["showtime_id", "date", "hall_type", "hall_id", "slot", "slot_hour",
                   "day_of_week", "event", "week_of_run", "capacity", "film_id", "segment"]


def results_dir() -> Any:
    out = reports_dir() / "results"
    out.mkdir(parents=True, exist_ok=True)
    return out


def stable_seed(seed: int, key: str) -> int:
    """Per-showtime seed that, unlike hash(), is identical in every Python process."""
    return seed * 1_000_003 + zlib.crc32(key.encode())


def _slot_time(slot: str) -> time:
    hour, minute = slot.split(":")
    return time(int(hour), int(minute))


def load_test_frame() -> pd.DataFrame:
    """Test-period showtimes joined to the hidden truth used only to draw sales."""
    cfg = evaluation_config()["test_period"]
    df = pd.read_parquet(data_dir() / "generated" / "showtimes.parquet")
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"].between(pd.Timestamp(cfg["start"]), pd.Timestamp(cfg["end"]))]
    truth = pd.read_parquet(data_dir() / "generated" / "ground_truth" / "lambdas.parquet")
    frame = df.merge(truth[["showtime_id", "lambda_at_ref_price", "true_elasticity"]],
                     on="showtime_id", how="left").reset_index(drop=True)
    days = frame["date"].dt.date
    frame["segment"] = [segment_for_showtime(d, int(h), int(w)) for d, h, w in
                        zip(days, frame["slot_hour"], frame["week_of_run"], strict=True)]
    frame["is_weekend_tier"] = [is_weekend(d) or is_thursday_night_slot(d, int(h))
                                for d, h in zip(days, frame["slot_hour"], strict=True)]
    frame["slot_time"] = frame["slot"].astype(str).map(_slot_time)
    frame["list_price"] = [float(base_price(h, s)) for h, s in
                           zip(frame["hall_type"], frame["slot_time"], strict=True)]
    frame["ref_price"] = frame["hall_type"].map(reference_price)
    return frame


def forecast_lambdas(frame: pd.DataFrame) -> np.ndarray:
    """IDSS demand forecast at the reference price; computed once per experiment."""
    mean, _, _ = predict_demand(build_features(frame), load_forecaster("eval"))
    return mean


def deterministic_prices(frame: pd.DataFrame, lam_forecast: np.ndarray,
                         elasticity_bundle: dict, rules: BusinessRules,
                         true_scale: float = 1.0,
                         policies: tuple[str, ...] = POLICIES) -> dict[str, np.ndarray]:
    """Prices that do not depend on the random draws (everything except P0)."""
    out: dict[str, np.ndarray] = {}
    rows = list(frame.itertuples(index=False))
    if "P1" in policies:
        out["P1"] = np.array([price_p1(r.hall_type) for r in rows])
    if "P2" in policies:
        out["P2"] = np.array([price_p2(r.hall_type, r.slot_time, r.is_weekend_tier) for r in rows])
    if "P3" in policies:
        out["P3"] = _chained_prices(frame, rules, lam_forecast, np.array(
            [get_elasticity_for_segment(r.segment, elasticity_bundle) for r in rows]))
    if "P4" in policies:
        out["P4"] = _chained_prices(frame, rules, frame["lambda_at_ref_price"].to_numpy(float),
                                    frame["true_elasticity"].to_numpy(float) * true_scale)
    return out


def _chained_prices(frame: pd.DataFrame, rules: BusinessRules, lam: np.ndarray,
                    elasticity: np.ndarray) -> np.ndarray:
    """
    Optimize day by day per hall and slot so the day-to-day change limit binds,
    starting from the list price charged before the period began.
    """
    prices = np.empty(len(frame))
    yesterday: dict[tuple[str, str], float] = {}
    for i in frame.sort_values(["date", "hall_id", "slot"]).index:
        r = frame.loc[i]
        key = (str(r["hall_id"]), str(r["slot"]))
        prices[i] = price_optimized(str(r["hall_type"]), int(r["capacity"]), int(r["slot_hour"]),
                                    int(r["week_of_run"]), float(lam[i]), float(elasticity[i]),
                                    rules, yesterday.get(key, float(r["list_price"])))
        yesterday[key] = prices[i]
    return prices


def simulate_sales(frame: pd.DataFrame, prices: dict[str, np.ndarray], seed: int,
                   true_scale: float = 1.0, include_p0: bool = True) -> pd.DataFrame:
    """Draw tickets for every policy from the same hidden demand and random stream."""
    promo_cfg = simulation_config()["pricing_history"]
    show_cost = float(evaluation_config()["show_cost_sar"])
    records: list[dict] = []
    for i, r in enumerate(frame.itertuples(index=False)):
        sid = str(r.showtime_id)
        show_prices = {name: float(p[i]) for name, p in prices.items()}
        if include_p0:
            promo_rng = np.random.default_rng(stable_seed(seed, sid + "|promo"))
            show_prices["P0"] = price_p0(r.list_price, promo_cfg, bool(r.is_promo_week), promo_rng)
        elasticity = float(r.true_elasticity) * true_scale
        for policy, price in show_prices.items():
            rng = np.random.default_rng(stable_seed(seed, sid))
            sold = tickets_sold(float(r.lambda_at_ref_price), price, float(r.ref_price),
                                elasticity, int(r.capacity), rng)
            revenue = price * sold
            records.append({"row": i, "policy": policy, "price": price,
                            "tickets_sold": sold, "revenue": revenue,
                            "profit": revenue - show_cost})
    sales = pd.DataFrame(records)
    out = frame[_RESULT_COLUMNS].iloc[sales["row"]].reset_index(drop=True)
    out = pd.concat([out, sales.drop(columns="row")], axis=1)
    out["is_soldout"] = (out["tickets_sold"] >= out["capacity"]).astype(int)
    out["occupancy"] = out["tickets_sold"] / out["capacity"].clip(lower=1)
    return out


def run_evaluation(seed: int = 42, write: bool = True) -> pd.DataFrame:
    """All five policies over the test period for one seed."""
    frame = load_test_frame()
    prices = deterministic_prices(frame, forecast_lambdas(frame), load_elasticity("eval"),
                                  load_rules())
    out = simulate_sales(frame, prices, seed).sort_values(["showtime_id", "policy"])
    if write:
        out.to_csv(results_dir() / "policy_comparison.csv", index=False)
    logger.info("Evaluation done: %d showtime x policy rows", len(out))
    return out


def gap_closed(values: pd.Series, policies: pd.Series) -> pd.Series:
    """Share of the current-practice-to-oracle gap a policy closes (P0 = 0, P4 = 1)."""
    p0 = float(values[policies == "P0"].iloc[0])
    p4 = float(values[policies == "P4"].iloc[0])
    return (values - p0) / (p4 - p0) if p4 != p0 else values * np.nan


def summarize_policies(df: pd.DataFrame, write: bool = True) -> pd.DataFrame:
    """One row per policy: revenue, profit, prices, occupancy and gap closed."""
    agg = df.groupby("policy").agg(
        total_revenue=("revenue", "sum"),
        total_profit=("profit", "sum"),
        avg_price=("price", "mean"),
        avg_occupancy=("occupancy", "mean"),
        sold_out_rate=("is_soldout", "mean"),
        total_tickets=("tickets_sold", "sum"),
        n_shows=("showtime_id", "count"),
    ).reset_index()
    agg["avg_ticket_price"] = agg["total_revenue"] / agg["total_tickets"].clip(lower=1)
    period = evaluation_config()["test_period"]
    n_days = (date.fromisoformat(period["end"]) - date.fromisoformat(period["start"])).days + 1
    agg["revenue_per_screen"] = agg["total_revenue"] / (len(simulation_config()["halls"]) * n_days)
    p0 = agg.set_index("policy").loc["P0"]
    agg["revenue_lift_vs_p0"] = agg["total_revenue"] / p0["total_revenue"] - 1
    agg["profit_lift_vs_p0"] = agg["total_profit"] / p0["total_profit"] - 1
    agg["p0_p4_gap_closed"] = gap_closed(agg["total_revenue"], agg["policy"])
    if write:
        agg.to_csv(results_dir() / "policy_summary.csv", index=False)
    return agg


def _breakdown(df: pd.DataFrame, by: str, filename: str) -> pd.DataFrame:
    agg = df.groupby(["policy", by]).agg(
        total_revenue=("revenue", "sum"),
        total_profit=("profit", "sum"),
        avg_price=("price", "mean"),
        avg_occupancy=("occupancy", "mean"),
        sold_out_rate=("is_soldout", "mean"),
        n_shows=("showtime_id", "count"),
    ).reset_index()
    agg.to_csv(results_dir() / filename, index=False)
    return agg


def summarize_by_segment(df: pd.DataFrame) -> pd.DataFrame:
    """Per policy and elasticity segment, including opening week."""
    return _breakdown(df, "segment", "breakdown_by_segment.csv")


def summarize_by_hall(df: pd.DataFrame) -> pd.DataFrame:
    """Per policy and hall type."""
    return _breakdown(df, "hall_type", "breakdown_by_hall.csv")
