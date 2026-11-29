"""
Evaluation runner.

Runs all 5 policies over the test period (Apr-Jun 2026) using
common random numbers. Computes full metric tables including segment
breakdowns, sensitivity analysis, and robustness over 20 seeds.
"""

from __future__ import annotations

import logging
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from cinema_idss.config import data_dir, evaluation_config, simulation_config
from cinema_idss.evaluation.policies import policy_p0, policy_p1, policy_p2, policy_p3, policy_p4
from cinema_idss.knowledge.rules import load_rules
from cinema_idss.models.elasticity import get_elasticity_for_segment, load_elasticity
from cinema_idss.models.features import build_features
from cinema_idss.models.forecasting import load_forecaster, predict_demand
from cinema_idss.simulation.calendar import demand_segment
from cinema_idss.simulation.cinema import base_price as get_base_price
from cinema_idss.simulation.cinema import reference_price

logger = logging.getLogger(__name__)

RESULTS_DIR = Path(__file__).parent.parent.parent.parent / "reports" / "results"


def _load_test_data() -> pd.DataFrame:
    ecfg = evaluation_config()
    df = pd.read_parquet(data_dir() / "generated" / "showtimes.parquet")
    df["date"] = pd.to_datetime(df["date"])
    test_start = ecfg["test_period"]["start"]
    test_end = ecfg["test_period"]["end"]
    return df[(df["date"] >= test_start) & (df["date"] <= test_end)].copy()


def _load_ground_truth() -> pd.DataFrame:
    return pd.read_parquet(data_dir() / "generated" / "ground_truth" / "lambdas.parquet")


def run_evaluation(seed: int = 42) -> pd.DataFrame:
    """
    Run all 5 policies over the test period.

    Returns a DataFrame with one row per showtime × policy.
    """
    test_df = _load_test_data()
    gt_df = _load_ground_truth()
    merged = test_df.merge(gt_df[["showtime_id", "lambda_at_ref_price", "true_elasticity"]],
                           on="showtime_id", how="left")

    forecaster = load_forecaster()
    elasticity_model = load_elasticity()
    rules = load_rules()
    cfg = simulation_config()
    promo_cfg = cfg["pricing_history"]

    np.random.default_rng(seed)

    feature_df = build_features(merged)
    lambda_forecast_all, _, _ = predict_demand(feature_df, forecaster)

    results: list[dict] = []

    for idx, row in merged.iterrows():
        hall_type = str(row["hall_type"])
        capacity = int(row["capacity"])
        slot_str = str(row["slot"])
        slot_hour = int(row["slot_hour"])
        slot_time = _str_to_time(slot_str)
        week_of_run = int(row["week_of_run"])
        d = row["date"].date()

        lam_true = float(row.get("lambda_at_ref_price") or 0)
        elas_true = float(row.get("true_elasticity") or 1.3)
        ref_p = reference_price(hall_type)
        list_p = get_base_price(hall_type, slot_time)
        is_promo_week = bool(row["is_promo_week"])

        # Forecast lambda from model
        lam_forecast = float(lambda_forecast_all[idx]) if idx < len(lambda_forecast_all) else lam_true

        # Estimated elasticity
        segment = demand_segment(d, slot_hour)
        elas_estimate = get_elasticity_for_segment(segment, elasticity_model)

        # Common random numbers: each policy uses a fresh generator seeded identically
        def fresh_rng() -> np.random.Generator:  # noqa: B023
            return np.random.default_rng(seed + abs(hash(str(row["showtime_id"]))) % 100000)  # noqa: B023

        for policy_name, policy_fn in [
            ("P0", lambda: policy_p0(hall_type, slot_time, list_p, lam_true, ref_p, elas_true,  # noqa: B023
                                      capacity, fresh_rng(), promo_cfg, is_promo_week)),  # noqa: B023
            ("P1", lambda: policy_p1(hall_type, capacity, lam_true, ref_p, elas_true, fresh_rng())),  # noqa: B023
            ("P2", lambda: policy_p2(hall_type, slot_time, capacity, lam_true, ref_p, elas_true, fresh_rng())),  # noqa: B023
            ("P3", lambda: policy_p3(hall_type, slot_time, capacity, week_of_run,  # noqa: B023
                                      lam_forecast, elas_estimate,  # noqa: B023
                                      lam_true, elas_true, rules, fresh_rng())),  # noqa: B023
            ("P4", lambda: policy_p4(hall_type, slot_time, capacity, week_of_run,  # noqa: B023
                                      lam_true, elas_true, rules, fresh_rng())),  # noqa: B023
        ]:
            p, sold, rev = policy_fn()
            results.append({
                "showtime_id": row["showtime_id"],
                "date": row["date"],
                "hall_type": hall_type,
                "hall_id": row["hall_id"],
                "slot": slot_str,
                "slot_hour": slot_hour,
                "day_of_week": int(row["day_of_week"]),
                "event": str(row["event"]),
                "week_of_run": week_of_run,
                "capacity": capacity,
                "film_id": str(row["film_id"]),
                "policy": policy_name,
                "price": p,
                "tickets_sold": sold,
                "revenue": rev,
                "is_soldout": int(sold >= capacity),
                "occupancy": sold / capacity if capacity > 0 else 0.0,
            })

    out = pd.DataFrame(results)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out.to_csv(RESULTS_DIR / "policy_comparison.csv", index=False)
    logger.info("Evaluation done: %d showtime × policy rows", len(out))
    return out


def summarize_policies(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate per-policy metrics for the summary table."""
    agg = df.groupby("policy").agg(
        total_revenue=("revenue", "sum"),
        avg_price=("price", "mean"),
        avg_occupancy=("occupancy", "mean"),
        sold_out_rate=("is_soldout", "mean"),
        total_tickets=("tickets_sold", "sum"),
        n_shows=("showtime_id", "count"),
    ).reset_index()

    n_halls = len(simulation_config()["halls"])
    n_days = (date.fromisoformat(evaluation_config()["test_period"]["end"]) -
               date.fromisoformat(evaluation_config()["test_period"]["start"])).days + 1
    agg["revenue_per_screen"] = agg["total_revenue"] / (n_halls * n_days)

    p0_rev = float(agg.loc[agg["policy"] == "P0", "total_revenue"].iloc[0])
    p4_rev = float(agg.loc[agg["policy"] == "P4", "total_revenue"].iloc[0])
    gap = p4_rev - p0_rev
    agg["p0_p4_gap_closed"] = agg["total_revenue"].apply(
        lambda r: (r - p0_rev) / gap if gap > 0 else float("nan")
    )

    agg.to_csv(RESULTS_DIR / "policy_summary.csv", index=False)
    return agg


def summarize_by_segment(df: pd.DataFrame) -> pd.DataFrame:
    """Per-policy × demand-segment breakdown."""
    from cinema_idss.simulation.calendar import demand_segment as _seg

    df = df.copy()
    df["demand_segment"] = df.apply(
        lambda r: "opening_week" if r["week_of_run"] == 1
        else _seg(r["date"].date() if hasattr(r["date"], "date") else r["date"],
                  int(r["slot_hour"])),
        axis=1,
    )
    agg = df.groupby(["policy", "demand_segment"]).agg(
        total_revenue=("revenue", "sum"),
        avg_price=("price", "mean"),
        avg_occupancy=("occupancy", "mean"),
        n_shows=("showtime_id", "count"),
    ).reset_index()
    agg.to_csv(RESULTS_DIR / "breakdown_by_segment.csv", index=False)
    return agg


def summarize_by_hall(df: pd.DataFrame) -> pd.DataFrame:
    """Per-policy × hall-type breakdown."""
    agg = df.groupby(["policy", "hall_type"]).agg(
        total_revenue=("revenue", "sum"),
        avg_price=("price", "mean"),
        avg_occupancy=("occupancy", "mean"),
        sold_out_rate=("is_soldout", "mean"),
        n_shows=("showtime_id", "count"),
    ).reset_index()
    agg.to_csv(RESULTS_DIR / "breakdown_by_hall.csv", index=False)
    return agg


def robustness_summary(n_seeds: int = 20) -> pd.DataFrame:
    """
    Run evaluation over n_seeds seeds and report mean ± 95% CI for each policy.

    Uses common random numbers so each seed produces a consistent set of
    demand realizations across all 5 policies.
    """
    rows = []
    for s in range(n_seeds):
        df_s = run_evaluation(seed=s)
        agg_s = df_s.groupby("policy")["revenue"].sum().reset_index()
        agg_s["seed"] = s
        rows.append(agg_s)
        logger.info("Robustness seed %d done", s)

    all_seeds = pd.concat(rows)
    summary = all_seeds.groupby("policy")["revenue"].agg(
        mean_revenue="mean",
        std_revenue="std",
        n="count",
    ).reset_index()
    summary["ci95_lo"] = summary["mean_revenue"] - 1.96 * summary["std_revenue"] / np.sqrt(summary["n"])
    summary["ci95_hi"] = summary["mean_revenue"] + 1.96 * summary["std_revenue"] / np.sqrt(summary["n"])

    # P0-to-P4 gap closed
    p0_mean = float(summary.loc[summary["policy"] == "P0", "mean_revenue"].iloc[0])
    p4_mean = float(summary.loc[summary["policy"] == "P4", "mean_revenue"].iloc[0])
    gap = p4_mean - p0_mean
    summary["gap_closed"] = (summary["mean_revenue"] - p0_mean) / gap if gap > 0 else float("nan")

    summary.to_csv(RESULTS_DIR / "robustness_summary.csv", index=False)
    return summary


def sensitivity_analysis() -> pd.DataFrame:
    """
    Vary elasticity estimates ±20% and show P3 revenue impact.

    Two scenarios:
      - low_elas: estimated elasticity × 0.8 (more inelastic than estimated)
      - high_elas: estimated elasticity × 1.2 (more elastic than estimated)
    """
    from cinema_idss.models.elasticity import load_elasticity

    base_df = run_evaluation(seed=42)
    base_p3 = float(base_df.loc[base_df["policy"] == "P3", "revenue"].sum())

    rows = [{"scenario": "baseline", "elasticity_scale": 1.0,
             "p3_revenue": base_p3, "p3_revenue_delta": 0.0}]

    model_bundle = load_elasticity()
    estimates = model_bundle["estimates"].copy()

    for label, scale in [("low_elas", 0.8), ("high_elas", 1.2)]:
        scaled = estimates.copy()
        scaled["elasticity"] = (scaled["elasticity"] * scale).clip(lower=0.1)
        modified_bundle = {"estimates": scaled, "recovery": model_bundle.get("recovery")}
        df_s = run_evaluation_with_elasticity(seed=42, elasticity_bundle=modified_bundle)
        p3_rev = float(df_s.loc[df_s["policy"] == "P3", "revenue"].sum())
        rows.append({"scenario": label, "elasticity_scale": scale,
                     "p3_revenue": p3_rev, "p3_revenue_delta": p3_rev - base_p3})
        logger.info("Sensitivity %s: P3 revenue = %.0f (delta %.0f)", label, p3_rev, p3_rev - base_p3)

    out = pd.DataFrame(rows)
    out.to_csv(RESULTS_DIR / "sensitivity_analysis.csv", index=False)
    return out


def run_evaluation_with_elasticity(seed: int = 42, elasticity_bundle: dict | None = None) -> pd.DataFrame:
    """Like run_evaluation but accepts an external elasticity bundle for sensitivity analysis."""
    test_df = _load_test_data()
    gt_df = _load_ground_truth()
    merged = test_df.merge(gt_df[["showtime_id", "lambda_at_ref_price", "true_elasticity"]],
                           on="showtime_id", how="left")

    forecaster = load_forecaster()
    if elasticity_bundle is None:
        elasticity_bundle = load_elasticity()
    rules = load_rules()
    cfg = simulation_config()
    promo_cfg = cfg["pricing_history"]

    np.random.default_rng(seed)
    feature_df = build_features(merged)
    lambda_forecast_all, _, _ = predict_demand(feature_df, forecaster)

    results: list[dict] = []
    for idx, row in merged.iterrows():
        hall_type = str(row["hall_type"])
        capacity = int(row["capacity"])
        slot_str = str(row["slot"])
        slot_hour = int(row["slot_hour"])
        slot_time = _str_to_time(slot_str)
        week_of_run = int(row["week_of_run"])
        d = row["date"].date()

        lam_true  = float(row.get("lambda_at_ref_price") or 0)
        elas_true = float(row.get("true_elasticity") or 1.3)
        ref_p     = reference_price(hall_type)
        list_p    = get_base_price(hall_type, slot_time)
        is_promo_week = bool(row["is_promo_week"])

        lam_forecast = float(lambda_forecast_all[idx]) if idx < len(lambda_forecast_all) else lam_true
        segment = demand_segment(d, slot_hour)
        elas_estimate = get_elasticity_for_segment(segment, elasticity_bundle)

        def fresh_rng() -> np.random.Generator:  # noqa: B023
            return np.random.default_rng(seed + abs(hash(str(row["showtime_id"]))) % 100000)  # noqa: B023

        for policy_name, policy_fn in [
            ("P0", lambda: policy_p0(hall_type, slot_time, list_p, lam_true, ref_p, elas_true,  # noqa: B023
                                      capacity, fresh_rng(), promo_cfg, is_promo_week)),  # noqa: B023
            ("P3", lambda: policy_p3(hall_type, slot_time, capacity, week_of_run,  # noqa: B023
                                      lam_forecast, elas_estimate,  # noqa: B023
                                      lam_true, elas_true, rules, fresh_rng())),  # noqa: B023
        ]:
            p, sold, rev = policy_fn()
            results.append({
                "showtime_id": row["showtime_id"],
                "policy": policy_name,
                "price": p, "tickets_sold": sold, "revenue": rev,
            })

    return pd.DataFrame(results)


def _str_to_time(s: str):
    from datetime import time
    h, m = s.split(":")
    return time(int(h), int(m))
