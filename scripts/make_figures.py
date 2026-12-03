"""
Generate all report figures as SVG + 300-dpi PNG + backing CSV.

Run via: make figures   or   python scripts/make_figures.py
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

RESULTS = ROOT / "reports" / "results"
FIGURES = ROOT / "reports" / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

# Design system colors from proposal deck
CREAM = "#F5EDD8"
RED = "#8B1A2C"
GOLD = "#C9A227"
CHARCOAL = "#2C2C2C"
LIGHT_GRAY = "#E8E0CC"

plt.rcParams.update({
    "figure.facecolor": CREAM,
    "axes.facecolor": CREAM,
    "text.color": CHARCOAL,
    "axes.labelcolor": CHARCOAL,
    "xtick.color": CHARCOAL,
    "ytick.color": CHARCOAL,
    "axes.edgecolor": CHARCOAL,
    "font.family": "sans-serif",
})


def _save(fig: plt.Figure, name: str, df: pd.DataFrame | None = None) -> None:
    fig.savefig(FIGURES / f"{name}.svg", bbox_inches="tight")
    fig.savefig(FIGURES / f"{name}.png", dpi=300, bbox_inches="tight")
    if df is not None:
        df.to_csv(FIGURES / f"{name}.csv", index=False)
    plt.close(fig)
    logger.info("Saved %s (.svg, .png%s)", name, ", .csv" if df is not None else "")


def fig_policy_comparison() -> None:
    path = RESULTS / "policy_summary.csv"
    if not path.exists():
        logger.warning("policy_summary.csv not found; skipping")
        return
    df = pd.read_csv(path)
    policies = df["policy"].tolist()
    revenues = (df["total_revenue"] / 1e6).tolist()

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(policies, revenues, color=[RED if p == "P3" else GOLD if p == "P4" else LIGHT_GRAY for p in policies])
    ax.set_title("Total Revenue by Policy — Test Period Apr-Jun 2026", fontsize=14, color=CHARCOAL, pad=12)
    ax.set_ylabel("Revenue (SAR million)", color=CHARCOAL)
    ax.set_xlabel("Policy", color=CHARCOAL)
    for bar, rev in zip(bars, revenues, strict=False):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.2,
                f"SAR {rev:.1f}M", ha="center", va="bottom", fontsize=9, color=CHARCOAL)
    fig.tight_layout()
    _save(fig, "policy_comparison", df)


def fig_calibration() -> None:
    cal_path = RESULTS / "calibration.csv"
    real_path = ROOT / "data" / "calibration" / "monthly_revenue_2025.csv"
    if not cal_path.exists():
        logger.warning("calibration.csv not found; skipping")
        return

    cal = pd.read_csv(cal_path)
    real = pd.read_csv(real_path) if real_path.exists() else None

    fig, ax = plt.subplots(figsize=(12, 5))
    months = cal[cal["year"] == 2025]["month"].tolist()
    sim_rev = (cal[cal["year"] == 2025]["revenue"] / 1e6).tolist()
    ax.plot(months, sim_rev, "-o", color=RED, label="Simulated (single cinema)")
    if real is not None:
        # Scale real to single cinema (1/62 of national)
        real_scaled = (real["revenue_sar_m"] / 62).tolist()
        ax.plot(real["month"].tolist(), real_scaled, "--s", color=GOLD, label="National ÷ 62 (target)")
    ax.set_title("Monthly Revenue Calibration — 2025", fontsize=14, color=CHARCOAL, pad=12)
    ax.set_xlabel("Month", color=CHARCOAL)
    ax.set_ylabel("Revenue (SAR million)", color=CHARCOAL)
    ax.legend()
    fig.tight_layout()
    _save(fig, "calibration", cal)


def fig_elasticity_recovery() -> None:
    path = RESULTS / "elasticity_recovery.csv"
    if not path.exists():
        logger.warning("elasticity_recovery.csv not found; skipping")
        return
    df = pd.read_csv(path)

    fig, ax = plt.subplots(figsize=(8, 5))
    range(len(df))
    ax.barh([s.replace("_", " ") for s in df["segment"]], df["true_elasticity"],
            color=LIGHT_GRAY, label="True elasticity", height=0.4, align="center")
    ax.barh([s.replace("_", " ") for s in df["segment"]], df["elasticity"],
            color=RED, label="Estimated elasticity", height=0.2, align="center")
    ax.errorbar(df["elasticity"],
                range(len(df)),
                xerr=[df["elasticity"] - df["ci_lo"], df["ci_hi"] - df["elasticity"]],
                fmt="none", color=CHARCOAL, capsize=4, label="95% CI")
    ax.set_title("Elasticity Recovery: Estimated vs True", fontsize=14, color=CHARCOAL, pad=12)
    ax.set_xlabel("Price Elasticity", color=CHARCOAL)
    ax.legend()
    fig.tight_layout()
    _save(fig, "elasticity_recovery", df)

POLICY_LABELS = {"P0": "Current\npractice", "P1": "Single\nfixed price", "P2": "Weekday/\nweekend tiers",
                 "P3": "IDSS", "P4": "Oracle"}
POLICY_COLORS = {"P0": "#6B7280", "P1": "#3B82F6", "P2": "#8B5CF6", "P3": RED, "P4": GOLD}


def fig_profit_by_policy() -> None:
    df = pd.read_csv(RESULTS / "policy_summary.csv")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    bars = ax.bar([POLICY_LABELS[p] for p in df["policy"]], df["total_profit"] / 1e6,
                  color=[POLICY_COLORS[p] for p in df["policy"]])
    for bar, lift in zip(bars, df["profit_lift_vs_p0"], strict=True):
        ax.annotate(f"{lift:+.1%}", (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    ha="center", va="bottom", fontsize=10, color=CHARCOAL)
    ax.set_ylabel("Profit, SAR million (Apr-Jun 2026)")
    ax.set_ylim(0.8, df["total_profit"].max() / 1e6 * 1.04)
    ax.set_title("Profit by pricing policy (labels: change vs current practice)", fontsize=13, pad=10)
    _save(fig, "profit_by_policy", df[["policy", "total_revenue", "total_profit", "profit_lift_vs_p0"]])


def fig_sensitivity() -> None:
    df = pd.read_csv(RESULTS / "sensitivity_analysis.csv")
    fig, ax = plt.subplots(figsize=(8, 5))
    lift = df["p3_lift_vs_p0"] * 100
    ax.barh(df["scenario"], lift, color=[RED if v >= 0 else "#9CA3AF" for v in lift])
    ax.axvline(0, color=CHARCOAL, linewidth=1)
    ax.invert_yaxis()
    ax.set_xlabel("IDSS revenue change vs current practice (%)")
    ax.set_title("Sensitivity: estimates, rules and audience price-sensitivity", fontsize=13, pad=10)
    _save(fig, "sensitivity", df)


def fig_forecast_accuracy() -> None:
    df = pd.read_csv(RESULTS / "forecast_metrics.csv")
    names = {"lgbm": "LightGBM\n(tuned)", "linear": "Poisson GLM", "naive": "Hall/day/slot\naverage"}
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for ax, col, label in [(axes[0], "wape", "WAPE (%)"), (axes[1], "bias", "Bias (%)")]:
        ax.bar([names[m] for m in df["model"]], df[col] * 100,
               color=[RED if m == "lgbm" else "#9CA3AF" for m in df["model"]])
        ax.axhline(0, color=CHARCOAL, linewidth=1)
        ax.set_ylabel(label)
    fig.suptitle("Demand forecast accuracy, held-out test period", fontsize=13)
    fig.tight_layout()
    _save(fig, "forecast_accuracy", df)


def fig_segment_prices() -> None:
    df = pd.read_csv(RESULTS / "breakdown_by_segment.csv")
    df = df[df["policy"].isin(["P0", "P3"])]
    wide = df.pivot(index="segment", columns="policy", values="avg_price")
    order = ["weekday_day", "weekday_night", "weekend_night", "opening_week"]
    wide = wide.reindex(order)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = range(len(order))
    ax.bar([i - 0.2 for i in x], wide["P0"], width=0.4, color=POLICY_COLORS["P0"], label="Current practice")
    ax.bar([i + 0.2 for i in x], wide["P3"], width=0.4, color=RED, label="IDSS")
    ax.set_xticks(list(x), [s.replace("_", " ") for s in order])
    ax.set_ylabel("Average price (SAR)")
    ax.set_title("Where the gain comes from: price by elasticity segment", fontsize=13, pad=10)
    ax.legend()
    _save(fig, "segment_prices", wide.reset_index())


def main() -> None:
    fig_policy_comparison()
    fig_calibration()
    fig_elasticity_recovery()
    fig_profit_by_policy()
    fig_sensitivity()
    fig_forecast_accuracy()
    fig_segment_prices()
    logger.info("All figures saved to %s", FIGURES)


if __name__ == "__main__":
    main()
