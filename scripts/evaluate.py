"""
Policy evaluation script.

Run via: make evaluate   or   python scripts/evaluate.py
Writes reports/results/ CSV files.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    from cinema_idss.evaluation.experiments import robustness_summary, sensitivity_analysis
    from cinema_idss.evaluation.runner import (
        results_dir,
        run_evaluation,
        summarize_by_hall,
        summarize_by_segment,
        summarize_policies,
    )
    from cinema_idss.models.forecasting import score_forecaster

    logger.info("Forecast accuracy on the test period")
    metrics = pd.DataFrame([{"model": name, **m} for name, m in score_forecaster().items()])
    metrics.to_csv(results_dir() / "forecast_metrics.csv", index=False)
    logger.info("\n%s", metrics.to_string(index=False))

    logger.info("Policy simulation (seed 42)")
    df = run_evaluation(seed=42)
    logger.info("\n%s", summarize_policies(df).to_string(index=False))
    seg = summarize_by_segment(df)
    logger.info("By segment (P3):\n%s", seg[seg["policy"] == "P3"].to_string(index=False))
    hall = summarize_by_hall(df)
    logger.info("By hall (P3):\n%s", hall[hall["policy"] == "P3"].to_string(index=False))

    logger.info("Sensitivity analysis")
    logger.info("\n%s", sensitivity_analysis().to_string(index=False))

    logger.info("Robustness over independent demand draws")
    logger.info("\n%s", robustness_summary().to_string(index=False))
    logger.info("Evaluation complete. Results in reports/results/")


if __name__ == "__main__":
    main()
