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


def main() -> None:
    fig_policy_comparison()
    fig_calibration()
    fig_elasticity_recovery()
    logger.info("All figures saved to %s", FIGURES)


if __name__ == "__main__":
    main()
