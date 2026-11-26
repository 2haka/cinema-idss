"""
Main data generation script.

Run via: make data   or   python scripts/generate_data.py
Writes data/generated/showtimes.parquet and data/generated/ground_truth/lambdas.parquet.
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
    from cinema_idss.simulation.generator import generate_dataset
    logger.info("Starting simulation data generation (seed=42)...")
    generate_dataset(seed=42)
    logger.info("Done.")


if __name__ == "__main__":
    main()
