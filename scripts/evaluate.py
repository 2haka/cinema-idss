"""
Policy evaluation script.

Run via: make evaluate   or   python scripts/evaluate.py
Writes reports/results/ CSV files.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    from cinema_idss.evaluation.runner import (
        robustness_summary,
        run_evaluation,
        sensitivity_analysis,
        summarize_by_hall,
        summarize_by_segment,
        summarize_policies,
    )
    from cinema_idss.models.forecasting import score_forecaster

    # ── Forecast metrics (A4) ────────────────────────────────────────────────
    logger.info("Computing forecast metrics for report...")
    import pandas as pd
    results_dir = ROOT / "reports" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)

    forecast_metrics = score_forecaster()
    metric_rows = []
    for model_name, m in forecast_metrics.items():
        metric_rows.append({
            "model": model_name,
            "mae": m["mae"], "rmse": m["rmse"],
            "wape": m["wape"], "mape": m.get("mape") or float("nan"),
        })
    pd.DataFrame(metric_rows).to_csv(results_dir / "forecast_metrics.csv", index=False)
    logger.info("Forecast metrics:")
    for r in metric_rows:
        logger.info("  %-8s — MAE: %5.2f  RMSE: %5.2f  WAPE: %.3f  MAPE: %.3f",
                    r["model"], r["mae"], r["rmse"], r["wape"], r["mape"])

    # ── Main policy evaluation ───────────────────────────────────────────────
    logger.info("Running policy evaluation (seed=42)...")
    df = run_evaluation(seed=42)
    summary = summarize_policies(df)
    logger.info("Policy summary:\n%s", summary.to_string(index=False))

    # ── Breakdowns (A4) ──────────────────────────────────────────────────────
    logger.info("Computing breakdowns by segment and hall type...")
    seg_breakdown = summarize_by_segment(df)
    logger.info("Segment breakdown (P3):\n%s",
                seg_breakdown[seg_breakdown["policy"] == "P3"].to_string(index=False))
    hall_breakdown = summarize_by_hall(df)
    logger.info("Hall breakdown (P3):\n%s",
                hall_breakdown[hall_breakdown["policy"] == "P3"].to_string(index=False))

    # ── Sensitivity analysis (A4) ────────────────────────────────────────────
    logger.info("Running sensitivity analysis (elasticity ±20%%)...")
    sens = sensitivity_analysis()
    logger.info("Sensitivity:\n%s", sens.to_string(index=False))

    # ── Robustness over 20 seeds (A4) ────────────────────────────────────────
    logger.info("Running 20-seed robustness check (this may take several minutes)...")
    rob = robustness_summary(n_seeds=20)
    logger.info("Robustness (20 seeds):\n%s", rob.to_string(index=False))

    logger.info("Evaluation complete. Results in reports/results/")


if __name__ == "__main__":
    main()
