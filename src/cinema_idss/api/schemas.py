"""Pydantic schemas for API request and response bodies."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class ShowtimeRecommendation(BaseModel):
    showtime_id: str
    film_id: str
    film_title: str
    hall_id: str
    hall_type: str
    date: date
    slot: str
    base_price: float
    recommended_price: float
    expected_tickets: float
    expected_occupancy: float
    expected_revenue: float
    revenue_change: float
    confidence_low: float
    confidence_high: float
    status: str             # pending | approved | overridden
    rule_binding: list[str]
    week_of_run: int
    poster_path: str | None = None


class ShowtimeDetail(BaseModel):
    recommendation: ShowtimeRecommendation
    narrative: str
    shap_drivers: list[dict]
    revenue_curve: list[dict]
    rule_trace: dict


class DecisionAction(BaseModel):
    showtime_id: str
    action: str             # approve | override
    override_price: float | None = None
    final_price: float | None = None   # older clients send the override price here
    override_reason: str | None = None


class DecisionResponse(BaseModel):
    showtime_id: str
    action: str
    final_price: float
    created_at: datetime


class RuleUpdateRequest(BaseModel):
    rule_key: str
    new_value: Any
    reason: str = Field(min_length=5)


class WhatIfRequest(BaseModel):
    showtime_id: str
    price: float | None = None
    day_of_week: int | None = None
    slot_hour: int | None = None
    hall_type: str | None = None


class WhatIfResponse(BaseModel):
    expected_tickets: float
    expected_occupancy: float
    expected_revenue: float
    narrative: str


class OverviewKPIs(BaseModel):
    week_label: str
    total_revenue: float
    revenue_change_pct: float
    avg_occupancy: float
    sold_out_count: int
    low_demand_alerts: int
    price_heatmap: list[dict]   # [{day, slot, avg_price, avg_occupancy}]


class PolicySummaryRow(BaseModel):
    policy: str
    total_revenue: float
    avg_price: float
    avg_occupancy: float
    sold_out_rate: float
    p0_p4_gap_closed: float | None = None


class ElasticityRow(BaseModel):
    segment: str
    estimated: float
    true_value: float
    ci_lo: float
    ci_hi: float
    within_ci: bool


class HealthResponse(BaseModel):
    status: str
    version: str
    demo_mode: bool
