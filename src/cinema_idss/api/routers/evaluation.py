"""Evaluation results router."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException

router = APIRouter(tags=["evaluation"])

RESULTS_DIR = Path(__file__).parent.parent.parent.parent.parent / "reports" / "results"


@router.get("/evaluation/policy-summary")
async def get_policy_summary():
    path = RESULTS_DIR / "policy_summary.csv"
    if not path.exists():
        raise HTTPException(404, "Evaluation not run yet. Run 'make evaluate'.")
    return pd.read_csv(path).to_dict(orient="records")


@router.get("/evaluation/policy-comparison")
async def get_policy_comparison(policy: str | None = None, limit: int = 500):
    path = RESULTS_DIR / "policy_comparison.csv"
    if not path.exists():
        raise HTTPException(404, "Evaluation not run yet. Run 'make evaluate'.")
    df = pd.read_csv(path)
    if policy:
        df = df[df["policy"] == policy]
    return df.head(limit).to_dict(orient="records")


@router.get("/evaluation/elasticity")
async def get_elasticity():
    path = RESULTS_DIR / "elasticity_recovery.csv"
    if not path.exists():
        raise HTTPException(404, "Elasticity not estimated yet. Run 'make train'.")
    return pd.read_csv(path).to_dict(orient="records")


@router.get("/evaluation/calibration")
async def get_calibration():
    path = RESULTS_DIR / "calibration.csv"
    if not path.exists():
        raise HTTPException(404, "Calibration data not available.")
    return pd.read_csv(path).to_dict(orient="records")
