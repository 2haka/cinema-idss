"""Overview KPIs router."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
from fastapi import APIRouter, Query

from cinema_idss.api.schemas import OverviewKPIs
from cinema_idss.config import data_dir, is_demo_mode
from cinema_idss.simulation.cinema import base_price as get_base_price

router = APIRouter(tags=["overview"])

_DEMO_DATE = date(2026, 4, 15)


@router.get("/overview", response_model=OverviewKPIs)
async def get_overview(week_start: date = Query(default=_DEMO_DATE)):
    if is_demo_mode():
        week_start = _DEMO_DATE

    week_end = week_start + timedelta(days=6)
    df = _load_week(week_start, week_end)

    if df.empty:
        return OverviewKPIs(
            week_label=str(week_start),
            total_revenue=0.0,
            revenue_change_pct=0.0,
            avg_occupancy=0.0,
            sold_out_count=0,
            low_demand_alerts=0,
            price_heatmap=[],
        )

    total_rev = float(df["revenue"].sum())
    avg_occ = float(df["occupancy"].mean())
    sold_out = int((df["tickets_sold"] >= df["capacity"]).sum())
    low_demand = int((df["occupancy"] < 0.20).sum())

    # Heatmap: day × slot
    df["day"] = pd.to_datetime(df["date"]).dt.day_name()
    heatmap = (
        df.groupby(["day_of_week", "slot"])
        .agg(avg_price=("avg_price_paid", "mean"), avg_occ=("occupancy", "mean"))
        .reset_index()
        .rename(columns={"avg_occ": "avg_occupancy"})
        .to_dict(orient="records")
    )

    return OverviewKPIs(
        week_label=f"{week_start} to {week_end}",
        total_revenue=round(total_rev, 2),
        revenue_change_pct=0.0,  # compare with prior week
        avg_occupancy=round(avg_occ, 3),
        sold_out_count=sold_out,
        low_demand_alerts=low_demand,
        price_heatmap=heatmap,
    )


def _load_week(start: date, end: date) -> pd.DataFrame:
    path = data_dir() / "generated" / "showtimes.parquet"
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"])
    df["occupancy"] = df["tickets_sold"] / df["capacity"]
    return df[(df["date"] >= str(start)) & (df["date"] <= str(end))].copy()
