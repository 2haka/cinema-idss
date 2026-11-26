"""
Train demand forecaster and elasticity estimator.

Run via: make train   or   python scripts/train.py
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
    from cinema_idss.models.forecasting import train_forecaster
    from cinema_idss.models.elasticity import train_elasticity

    logger.info("Training demand forecaster...")
    metrics = train_forecaster(save=True)
    logger.info("Forecaster test metrics:")
    for model, m in metrics.items():
        logger.info("  %s — MAE: %.2f  RMSE: %.2f  WAPE: %.3f  MAPE: %.3f",
                    model, m["mae"], m["rmse"], m["wape"], m.get("mape") or float("nan"))

    logger.info("Training elasticity estimator...")
    result = train_elasticity(save=True)
    logger.info("Elasticity estimates:")
    logger.info(result["estimates"][["segment", "elasticity", "ci_lo", "ci_hi"]].to_string(index=False))
    logger.info("Recovery check:")
    logger.info(result["recovery"][["segment", "elasticity", "true_elasticity", "within_ci"]].to_string(index=False))

    logger.info("Training complete.")


if __name__ == "__main__":
    main()
