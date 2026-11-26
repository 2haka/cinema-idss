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
    from cinema_idss.evaluation.runner import run_evaluation, summarize_policies

    logger.info("Running policy evaluation (seed=42)...")
    df = run_evaluation(seed=42)
    summary = summarize_policies(df)
    logger.info("Policy summary:\n%s", summary.to_string(index=False))
    logger.info("Evaluation complete. Results in reports/results/")


if __name__ == "__main__":
    main()
