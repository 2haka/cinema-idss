"""
Robustness and sensitivity experiments around the main policy simulation.

Robustness repeats the sales draws over many seeds (prices do not depend on the
seed, so they are computed once). Sensitivity asks the question a reviewer will:
does the IDSS still beat current practice when its elasticity estimates are wrong,
when the rules are tighter or looser, or when the real audience is more or less
price-sensitive than the simulator assumes?
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from cinema_idss.config import business_rules_config, evaluation_config
from cinema_idss.evaluation.runner import (
    deterministic_prices,
    forecast_lambdas,
    gap_closed,
    load_test_frame,
    results_dir,
    simulate_sales,
)
from cinema_idss.knowledge.rules import load_rules
from cinema_idss.models.elasticity import load_elasticity

logger = logging.getLogger(__name__)

SENSITIVITY_SEED = 42
_Z95 = 1.96


def robustness_summary(n_seeds: int | None = None) -> pd.DataFrame:
    """Mean revenue and profit per policy with 95% CIs over independent demand draws."""
    cfg = evaluation_config()
    n = int(n_seeds or cfg["robustness_seeds"])
    base = int(cfg["robustness_base_seed"])
    frame = load_test_frame()
    prices = deterministic_prices(frame, forecast_lambdas(frame), load_elasticity("eval"),
                                  load_rules())

    per_seed = []
    for seed in range(base, base + n):
        sales = simulate_sales(frame, prices, seed)
        totals = sales.groupby("policy")[["revenue", "profit"]].sum().reset_index()
        totals["seed"] = seed
        per_seed.append(totals)
    runs = pd.concat(per_seed)

    summary = runs.groupby("policy").agg(
        mean_revenue=("revenue", "mean"), std_revenue=("revenue", "std"),
        mean_profit=("profit", "mean"), std_profit=("profit", "std"),
        n=("seed", "count"),
    ).reset_index()
    half = _Z95 * summary["std_revenue"] / np.sqrt(summary["n"])
    summary["ci95_lo"] = summary["mean_revenue"] - half
    summary["ci95_hi"] = summary["mean_revenue"] + half
    summary["gap_closed"] = gap_closed(summary["mean_revenue"], summary["policy"])

    wide = runs.pivot(index="seed", columns="policy", values="revenue")
    summary["seeds_beating_p0"] = [int((wide[p] > wide["P0"]).sum()) for p in summary["policy"]]
    summary.to_csv(results_dir() / "robustness_summary.csv", index=False)
    return summary


def _scenario_row(family: str, scenario: str, multiplier: float,
                  sales: pd.DataFrame) -> dict:
    totals = sales.groupby("policy")["revenue"].sum()
    p0, p3, p4 = float(totals["P0"]), float(totals["P3"]), float(totals["P4"])
    return {
        "family": family, "scenario": scenario, "multiplier": multiplier,
        "p0_revenue": p0, "p3_revenue": p3, "p4_revenue": p4,
        "p3_lift_vs_p0": p3 / p0 - 1,
        "gap_closed": (p3 - p0) / (p4 - p0) if p4 != p0 else float("nan"),
    }


def sensitivity_analysis() -> pd.DataFrame:
    """P3 versus P0 and the oracle under three families of what-ifs, one seed, same draws."""
    cfg = evaluation_config()
    frame = load_test_frame()
    lam = forecast_lambdas(frame)
    bundle = load_elasticity("eval")
    rules = load_rules()
    rows: list[dict] = []

    fixed = deterministic_prices(frame, lam, bundle, rules, policies=("P4",))
    for mult in cfg["elasticity_multipliers"]:
        scaled = bundle["estimates"].assign(elasticity=bundle["estimates"]["elasticity"] * mult)
        p3 = deterministic_prices(frame, lam, {"estimates": scaled}, rules, policies=("P3",))
        sales = simulate_sales(frame, {**fixed, **p3}, SENSITIVITY_SEED)
        rows.append(_scenario_row("estimated_elasticity", f"estimates x{mult}", float(mult), sales))
        logger.info("Sensitivity estimates x%.2f: P3 lift %.1f%%", mult, rows[-1]["p3_lift_vs_p0"] * 100)

    for name, overrides in cfg["rule_scenarios"].items():
        variant = load_rules({**business_rules_config(), **overrides})
        prices = deterministic_prices(frame, lam, bundle, variant, policies=("P3", "P4"))
        sales = simulate_sales(frame, prices, SENSITIVITY_SEED)
        rows.append(_scenario_row("rules", f"{name} rules", 1.0, sales))
        logger.info("Sensitivity %s rules: P3 lift %.1f%%", name, rows[-1]["p3_lift_vs_p0"] * 100)

    for mult in cfg["true_elasticity_multipliers"]:
        prices = deterministic_prices(frame, lam, bundle, rules, true_scale=float(mult),
                                      policies=("P3", "P4"))
        sales = simulate_sales(frame, prices, SENSITIVITY_SEED, true_scale=float(mult))
        rows.append(_scenario_row("true_elasticity", f"real audience x{mult}", float(mult), sales))
        logger.info("Sensitivity true x%.2f: P3 lift %.1f%%", mult, rows[-1]["p3_lift_vs_p0"] * 100)

    out = pd.DataFrame(rows)
    out.to_csv(results_dir() / "sensitivity_analysis.csv", index=False)
    return out
