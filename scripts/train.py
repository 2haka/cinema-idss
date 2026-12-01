"""
Train demand forecaster and elasticity estimator.

Run via: make train   or   python scripts/train.py [--skip-tuning]

1. Tune the forecaster with Optuna and time-series cross-validation over 2025.
2. Fit the evaluation-stage models (data before the test period).
3. Fit the first live models (data before config live.initial_cutoff). The manager
   console's "Retrain with new data" button extends them up to the demo date.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-tuning", action="store_true",
                        help="reuse models/tuned_params.json from the last tuning run")
    parser.add_argument("--reset-live", action="store_true",
                        help="only rebuild the live models at the initial cutoff (undo demo retrains)")
    args = parser.parse_args()

    from cinema_idss.config import models_config, reports_dir
    from cinema_idss.models.elasticity import train_elasticity
    from cinema_idss.models.forecasting import train_forecaster, train_live_forecaster
    from cinema_idss.models.tuning import tune_forecaster

    cutoff = pd.Timestamp(models_config()["live"]["initial_cutoff"])
    if args.reset_live:
        train_live_forecaster(cutoff, save=True)
        train_elasticity(save=True, stage="live", as_of=cutoff)
        (reports_dir() / "results" / "feedback_log.csv").unlink(missing_ok=True)
        logger.info("Live models reset to data before %s", cutoff.date())
        return

    if not args.skip_tuning:
        logger.info("Tuning forecaster hyperparameters (Optuna, time-series CV)...")
        logger.info("Best parameters: %s", tune_forecaster())

    logger.info("Evaluation-stage forecaster, test-period accuracy:")
    for model, m in train_forecaster(save=True).items():
        logger.info("  %-6s MAE %.2f  RMSE %.2f  WAPE %.3f  MAPE %.3f  bias %+.1f%%",
                    model, m["mae"], m["rmse"], m["wape"], m["mape"], m["bias"] * 100)

    logger.info("Evaluation-stage elasticity:")
    result = train_elasticity(save=True, stage="eval")
    logger.info("\n%s", result["recovery"].to_string(index=False))

    logger.info("First live models, data before %s", cutoff.date())
    train_live_forecaster(cutoff, save=True)
    train_elasticity(save=True, stage="live", as_of=cutoff)
    logger.info("Training complete.")


if __name__ == "__main__":
    main()
