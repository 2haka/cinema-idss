"""
Elasticity recovery check: compares estimates with the simulator's hidden values.

This is evaluation-only code. It is the one place that reads the true
elasticities, and nothing in models/ or optimization/ uses its output.
"""

from __future__ import annotations

import pandas as pd

from cinema_idss.config import simulation_config


def recovery_table(estimates: pd.DataFrame) -> pd.DataFrame:
    """Attach the hidden elasticity to each estimate and say whether the CI covers it."""
    truth = simulation_config()["elasticities"]
    out = estimates[["segment", "elasticity", "ci_lo", "ci_hi"]].copy()
    out["true_elasticity"] = out["segment"].map(truth).astype(float)
    out["recovery_error"] = (out["elasticity"] - out["true_elasticity"]).abs()
    out["within_ci"] = out["true_elasticity"].between(out["ci_lo"], out["ci_hi"])
    return out
