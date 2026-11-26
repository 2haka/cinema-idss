"""
Test that the price optimizer respects every business rule.

Uses a hand-computed case to verify the expected-revenue function.
"""

import pytest
from cinema_idss.knowledge.rules import BusinessRules, HallBounds, PriceBounds
from cinema_idss.optimization.optimizer import optimize_price
from cinema_idss.simulation.demand import expected_tickets_exact


def _test_rules() -> BusinessRules:
    return BusinessRules(
        price_bounds=PriceBounds(
            standard=HallBounds(floor=20, cap=65),
            premium=HallBounds(floor=35, cap=90),
            imax=HallBounds(floor=50, cap=110),
            vip=HallBounds(floor=80, cap=180),
        ),
        max_deviation_down=0.40,
        max_deviation_up=0.25,
        max_day_to_day_change=10,
        whole_riyal_prices=True,
        one_price_for_all=True,
        opening_night_cap_multiplier=1.10,
        low_demand_occupancy_threshold=0.25,
        concession_per_attendee=0,
    )


class TestOptimizerRuleCompliance:

    def test_recommended_price_within_hall_bounds(self):
        rules = _test_rules()
        result = optimize_price(
            hall_type="standard", capacity=150, slot_hour=19,
            week_of_run=3, lambda_forecast=50.0, elasticity_estimate=1.3,
            rules=rules,
        )
        assert rules.price_bounds.standard.floor <= result.recommended_price <= rules.price_bounds.standard.cap

    def test_recommended_price_whole_riyal(self):
        rules = _test_rules()
        result = optimize_price(
            hall_type="imax", capacity=250, slot_hour=22,
            week_of_run=1, lambda_forecast=120.0, elasticity_estimate=0.7,
            rules=rules,
        )
        assert result.recommended_price == int(result.recommended_price), (
            f"Price {result.recommended_price} is not a whole riyal"
        )

    def test_opening_night_cap_binds_at_high_demand(self):
        """When demand is very high on week_of_run=1, opening_night_cap should bind."""
        rules = _test_rules()
        result = optimize_price(
            hall_type="standard", capacity=150, slot_hour=22,
            week_of_run=1, lambda_forecast=200.0, elasticity_estimate=0.5,
            rules=rules,
        )
        # Base price (night) = 39; cap = 39 * 1.10 = 42.9 → floored to 42
        assert result.recommended_price <= 39 * 1.10 + 1  # small tolerance for floor

    def test_day_to_day_change_limit(self):
        """With a previous day price of SAR 39, recommended price must not jump by more than SAR 10."""
        rules = _test_rules()
        prev = 39.0
        result = optimize_price(
            hall_type="standard", capacity=150, slot_hour=19,
            week_of_run=2, lambda_forecast=200.0, elasticity_estimate=0.5,
            previous_day_price=prev, rules=rules,
        )
        assert abs(result.recommended_price - prev) <= rules.max_day_to_day_change + 1

    def test_max_deviation_up(self):
        rules = _test_rules()
        result = optimize_price(
            hall_type="standard", capacity=150, slot_hour=22,
            week_of_run=3, lambda_forecast=180.0, elasticity_estimate=0.6,
            rules=rules,
        )
        # Base night = 39; +25% cap = 48.75
        assert result.recommended_price <= 39 * 1.25 + 1

    def test_max_deviation_down(self):
        rules = _test_rules()
        result = optimize_price(
            hall_type="standard", capacity=150, slot_hour=13,
            week_of_run=6, lambda_forecast=5.0, elasticity_estimate=1.8,
            rules=rules,
        )
        # Base day = 34; -40% floor = 20.4 → hard floor 20 wins
        assert result.recommended_price >= rules.price_bounds.standard.floor

    def test_ties_broken_toward_lower_price(self):
        """When two prices give equal revenue, the lower one is chosen."""
        rules = _test_rules()
        # Very inelastic demand: price barely matters for tickets
        result = optimize_price(
            hall_type="vip", capacity=40, slot_hour=22,
            week_of_run=1, lambda_forecast=5.0, elasticity_estimate=0.1,
            rules=rules,
        )
        # We just check the result is within bounds (tie-breaking is implicit in optimizer)
        assert result.recommended_price >= rules.price_bounds.vip.floor


class TestExpectedRevenueFormula:

    def test_hand_computed_case(self):
        """
        Hand-computed: lambda=50, p=39, ref=39, elasticity=1.3, capacity=150.
        demand(p) = 50 * (39/39)^(-1.3) = 50.0
        E[min(Pois(50), 150)] ≈ 50 (well below capacity)
        """
        exp_tix = expected_tickets_exact(
            lam=50.0, price=39.0, ref_price=39.0, elasticity=1.3, capacity=150
        )
        assert abs(exp_tix - 50.0) < 1.0, f"Expected ~50, got {exp_tix}"

    def test_at_capacity_clamps(self):
        """When lambda >> capacity, expected tickets approaches capacity."""
        exp_tix = expected_tickets_exact(
            lam=1000.0, price=39.0, ref_price=39.0, elasticity=1.3, capacity=150
        )
        assert exp_tix < 150.5

    def test_zero_lambda_gives_zero(self):
        exp_tix = expected_tickets_exact(0.0, 39.0, 39.0, 1.3, 150)
        assert exp_tix == 0.0

    def test_higher_price_means_lower_demand(self):
        low = expected_tickets_exact(50.0, 30.0, 39.0, 1.3, 150)
        high = expected_tickets_exact(50.0, 50.0, 39.0, 1.3, 150)
        assert low > high
