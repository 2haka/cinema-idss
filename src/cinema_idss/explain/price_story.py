"""
Decompose a recommended price into steps a manager can check.

The optimizer maximises expected revenue under the business rules. Its answer can be
rebuilt in three moves, each of which the manager can verify on its own:

1. Price sensitivity: with exponential demand and plenty of seats, revenue peaks at
   reference price / elasticity, whatever the demand level.
2. Seats: if the forecast exceeds the seats left, the best price rises to ration them.
3. Rules: the knowledge base clips the result (caps, floors, day-to-day limit).

The same decomposition feeds the breakdown table, the narrative and the rule list,
so the three can never disagree.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time

from cinema_idss.knowledge.rule_engine import apply_rules
from cinema_idss.knowledge.rules import BusinessRules, load_rules
from cinema_idss.optimization.optimizer import optimize_price
from cinema_idss.simulation.cinema import base_price, reference_price
from cinema_idss.simulation.demand import expected_tickets_exact

SEGMENT_LABELS = {
    "weekday_day": "Weekday daytime",
    "weekday_night": "Weekday night",
    "weekend_night": "Weekend night",
    "opening_week": "Opening week",
}
SEGMENT_AUDIENCES = {
    "weekday_day": "Weekday daytime audiences",
    "weekday_night": "Weekday evening audiences",
    "weekend_night": "Weekend evening audiences",
    "opening_week": "Opening-week audiences",
}


@dataclass
class PriceStory:
    """Everything needed to explain one recommendation."""
    list_price: int
    sensitivity_price: int
    seats_price: int
    recommended_price: int
    elasticity: float
    segment: str
    forecast: float
    seats: int
    previous_day_price: float | None
    expected_tickets: float
    expected_revenue: float
    list_tickets: float
    list_revenue: float
    base_reason: str = ""
    binding_rules: list[str] = field(default_factory=list)
    rules: list[dict] = field(default_factory=list)
    steps: list[dict] = field(default_factory=list)
    curve: list[dict] = field(default_factory=list)

    @property
    def segment_label(self) -> str:
        return SEGMENT_LABELS.get(self.segment, self.segment.replace("_", " ").capitalize())

    @property
    def audience(self) -> str:
        return SEGMENT_AUDIENCES.get(self.segment, f"{self.segment_label} audiences")


def build_price_story(
    hall_type: str,
    seats: int,
    slot_hour: int,
    week_of_run: int,
    forecast: float,
    elasticity: float,
    segment: str,
    previous_day_price: float | None,
    rules: BusinessRules | None = None,
) -> PriceStory:
    """Explain the optimizer's price for one showtime as list -> sensitivity -> seats -> rules."""
    rules = rules or load_rules()
    bounds = rules.price_bounds.for_hall_type(hall_type)
    ref = reference_price(hall_type)
    list_p = int(base_price(hall_type, time(slot_hour, 0)))

    result = optimize_price(
        hall_type=hall_type, capacity=seats, slot_hour=slot_hour,
        week_of_run=week_of_run, lambda_forecast=forecast,
        elasticity_estimate=elasticity, previous_day_price=previous_day_price, rules=rules,
    )
    recommended = int(result.recommended_price)

    def tickets(p: float) -> float:
        return expected_tickets_exact(forecast, p, ref, elasticity, seats)

    sensitivity_p = int(round(ref / elasticity)) if elasticity > 0 else int(bounds.cap)
    seats_p = sensitivity_p
    if forecast > 0 and seats > 0:
        wide_grid = range(1, int(2 * bounds.cap) + 1)
        seats_p = max(wide_grid, key=lambda p: (p * tickets(p), -p))

    binding = apply_rules(float(seats_p), hall_type=hall_type, slot_hour=slot_hour,
                          week_of_run=week_of_run, previous_day_price=previous_day_price,
                          rules=rules).binding_rules

    curve = []
    for p in range(int(bounds.floor), int(bounds.cap) + 1):
        allowed = apply_rules(float(p), hall_type=hall_type, slot_hour=slot_hour,
                              week_of_run=week_of_run, previous_day_price=previous_day_price,
                              rules=rules).output_price == p
        t = tickets(p)
        curve.append({"price": p, "exp_tickets": round(t, 2),
                      "exp_revenue": round(p * t, 2), "allowed": allowed})

    list_t = tickets(list_p)
    story = PriceStory(
        list_price=list_p, sensitivity_price=sensitivity_p, seats_price=seats_p,
        recommended_price=recommended, elasticity=elasticity, segment=segment,
        forecast=forecast, seats=seats, previous_day_price=previous_day_price,
        expected_tickets=result.expected_tickets, expected_revenue=result.expected_revenue,
        list_tickets=list_t, list_revenue=list_p * list_t,
        base_reason=f"{_hall_label(hall_type)} hall, {slot_hour:02d}:00 show",
        binding_rules=binding, curve=curve,
    )
    story.rules = _rule_rows(story, hall_type, week_of_run, rules)
    story.steps = _steps(story)
    return story


def _rule_rows(story: PriceStory, hall_type: str, week_of_run: int,
               rules: BusinessRules) -> list[dict]:
    """Every rule in force for this showtime, in plain English, flagged if it binds."""
    bounds = rules.price_bounds.for_hall_type(hall_type)
    lp = story.list_price
    binds = set(story.binding_rules)
    rows = []
    if week_of_run == 1:
        rows.append({"rule": f"Opening-week cap: at most SAR {lp * rules.opening_night_cap_multiplier:.0f}",
                     "triggered": "opening_night_cap" in binds, "note": ""})
    rows += [
        {"rule": f"At most {rules.max_deviation_up:.0%} above list: SAR {lp * (1 + rules.max_deviation_up):.0f}",
         "triggered": "max_deviation_up" in binds, "note": ""},
        {"rule": f"At most {rules.max_deviation_down:.0%} below list: SAR {lp * (1 - rules.max_deviation_down):.0f}",
         "triggered": "max_deviation_down" in binds, "note": ""},
        {"rule": f"{hall_type.capitalize()} hall range: SAR {bounds.floor:.0f}-{bounds.cap:.0f}",
         "triggered": bool(binds & {"hall_floor", "hall_cap"}), "note": ""},
    ]
    if story.previous_day_price is not None:
        rows.append({"rule": f"Within SAR {rules.max_day_to_day_change:.0f} of yesterday's "
                             f"SAR {story.previous_day_price:.0f}",
                     "triggered": bool(binds & {"day_to_day_up", "day_to_day_down"}), "note": ""})
    return rows


def binding_rule_text(story: PriceStory) -> str:
    """The binding rules as a short phrase, e.g. 'the opening-week cap'."""
    names = {
        "opening_night_cap": "the opening-week cap",
        "max_deviation_up": "the limit above list price",
        "max_deviation_down": "the limit below list price",
        "hall_floor": "the hall's minimum price",
        "hall_cap": "the hall's maximum price",
        "day_to_day_up": "the day-to-day change limit",
        "day_to_day_down": "the day-to-day change limit",
    }
    phrases = list(dict.fromkeys(names.get(r, r) for r in story.binding_rules))
    return " and ".join(phrases)


def _hall_label(hall_type: str) -> str:
    return "IMAX" if hall_type == "imax" else hall_type.capitalize()


def _steps(story: PriceStory) -> list[dict]:
    """Breakdown rows from the list price to the recommendation; deltas add up exactly."""
    seats_reason = (
        f"Forecast {story.forecast:.0f} tickets for {story.seats} seats: "
        + ("busy shows could sell out, so the price rises"
           if story.seats_price != story.sensitivity_price else "seats do not run short")
    )
    binding_rows = [r["rule"] for r in story.rules if r["triggered"]]
    rule_text = "; ".join(binding_rows) if binding_rows else binding_rule_text(story)
    return [
        {"label": "Base price", "delta": 0, "price": story.list_price,
         "reason": story.base_reason or "List price for this hall and time"},
        {"label": "Opening week" if story.segment == "opening_week" else "Day / time",
         "delta": story.sensitivity_price - story.list_price, "price": story.sensitivity_price,
         "reason": f"{story.segment_label}, elasticity {story.elasticity:.2f}: "
                   f"revenue peaks at SAR {story.sensitivity_price} when seats are plentiful"},
        {"label": "Demand / capacity",
         "delta": story.seats_price - story.sensitivity_price, "price": story.seats_price,
         "reason": seats_reason},
        {"label": "Business rules",
         "delta": story.recommended_price - story.seats_price, "price": story.recommended_price,
         "reason": _rule_reason(rule_text, story.recommended_price - story.seats_price)},
    ]


def _rule_reason(rule_text: str, delta: int) -> str:
    if rule_text:
        return rule_text[0].upper() + rule_text[1:]
    return "No rule binds" if delta == 0 else "Best price the rules allow"
