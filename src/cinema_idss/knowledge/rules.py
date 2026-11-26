"""
Business and fairness rules, validated with Pydantic.

Loaded from config/business_rules.yaml. Changes are logged
to the decision log and trigger recommendation recomputation.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator


class HallBounds(BaseModel):
    floor: float = Field(gt=0)
    cap: float = Field(gt=0)

    @model_validator(mode="after")
    def cap_above_floor(self) -> "HallBounds":
        if self.cap <= self.floor:
            raise ValueError(f"cap ({self.cap}) must exceed floor ({self.floor})")
        return self


class PriceBounds(BaseModel):
    standard: HallBounds
    premium: HallBounds
    imax: HallBounds
    vip: HallBounds

    def for_hall_type(self, hall_type: str) -> HallBounds:
        return getattr(self, hall_type)


class BusinessRules(BaseModel):
    version: str = "1.0.0"
    price_bounds: PriceBounds
    max_deviation_down: float = Field(gt=0, le=1)
    max_deviation_up: float = Field(gt=0, le=1)
    max_day_to_day_change: float = Field(gt=0)
    whole_riyal_prices: bool = True
    one_price_for_all: bool = True
    opening_night_cap_multiplier: float = Field(gt=1)
    low_demand_occupancy_threshold: float = Field(gt=0, lt=1)
    concession_per_attendee: float = Field(ge=0, default=0)


_cached_rules: BusinessRules | None = None


def load_rules(rules_dict: dict | None = None) -> BusinessRules:
    """
    Load and validate business rules.

    Pass rules_dict to override the config file (used by the UI for live edits).
    """
    global _cached_rules
    if rules_dict is not None:
        return BusinessRules(**rules_dict)
    if _cached_rules is None:
        from cinema_idss.config import business_rules_config
        _cached_rules = BusinessRules(**business_rules_config())
    return _cached_rules


def invalidate_rules_cache() -> None:
    """Call after a rule change so the next load re-reads the config."""
    global _cached_rules
    _cached_rules = None
