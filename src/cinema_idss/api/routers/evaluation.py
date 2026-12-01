"""Evaluation results router: serves the CSVs written by `make train` and `make evaluate`."""

from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, HTTPException

from cinema_idss.config import reports_dir

router = APIRouter(tags=["evaluation"])


def _records(name: str, hint: str) -> list[dict[str, Any]]:
    path = reports_dir() / "results" / name
    if not path.exists():
        raise HTTPException(404, f"{name} not found. Run '{hint}'.")
    df = pd.read_csv(path)
    return df.astype(object).where(df.notna(), None).to_dict(orient="records")


@router.get("/evaluation/policy-summary")
async def get_policy_summary() -> list[dict[str, Any]]:
    return _records("policy_summary.csv", "make evaluate")


@router.get("/evaluation/policy-comparison")
async def get_policy_comparison(policy: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    rows = _records("policy_comparison.csv", "make evaluate")
    if policy:
        rows = [r for r in rows if r["policy"] == policy]
    return rows[:limit]


@router.get("/evaluation/robustness")
async def get_robustness() -> list[dict[str, Any]]:
    return _records("robustness_summary.csv", "make evaluate")


@router.get("/evaluation/sensitivity")
async def get_sensitivity() -> list[dict[str, Any]]:
    return _records("sensitivity_analysis.csv", "make evaluate")


@router.get("/evaluation/forecast-metrics")
async def get_forecast_metrics() -> list[dict[str, Any]]:
    return _records("forecast_metrics.csv", "make evaluate")


@router.get("/evaluation/tuning")
async def get_tuning() -> list[dict[str, Any]]:
    return _records("tuning_summary.csv", "make train")


@router.get("/evaluation/elasticity")
async def get_elasticity() -> list[dict[str, Any]]:
    return _records("elasticity_recovery.csv", "make train")


@router.get("/evaluation/calibration")
async def get_calibration() -> list[dict[str, Any]]:
    return _records("calibration.csv", "make data")
