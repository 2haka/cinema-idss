"""The price explanation must match the optimizer and name the rules that actually bind."""

from cinema_idss.explain.narrative import price_narrative
from cinema_idss.explain.price_story import build_price_story


def _story(**overrides):
    args = dict(hall_type="standard", seats=150, slot_hour=13, week_of_run=4,
                forecast=10.0, elasticity=1.8, segment="weekday_day", previous_day_price=None)
    args.update(overrides)
    return build_price_story(**args)


def test_steps_add_up_to_the_recommendation():
    story = _story()
    assert story.steps[0]["price"] == story.list_price
    assert story.list_price + sum(s["delta"] for s in story.steps) == story.recommended_price
    assert story.steps[-1]["price"] == story.recommended_price


def test_sensitivity_step_is_reference_over_elasticity():
    story = _story(elasticity=1.3)
    assert story.sensitivity_price == round(39 / 1.3)


def test_opening_week_cap_is_reported_as_binding():
    story = _story(week_of_run=1, elasticity=0.7, segment="opening_week")
    assert "opening_night_cap" in story.binding_rules
    assert any(r["triggered"] and r["rule"].startswith("Opening-week cap") for r in story.rules)
    assert "opening-week cap" in price_narrative(story)


def test_no_rule_flagged_when_the_optimum_is_allowed():
    story = _story(slot_hour=19, elasticity=1.0, segment="weekday_night")
    assert story.binding_rules == []
    assert not any(r["triggered"] for r in story.rules)


def test_day_to_day_limit_is_reported_as_binding():
    story = _story(previous_day_price=34.0)
    assert story.recommended_price == 24
    assert {"day_to_day_down"} == set(story.binding_rules)


def test_seats_step_moves_price_only_when_seats_run_short():
    calm = _story(forecast=10.0)
    busy = _story(forecast=400.0, seats=40, hall_type="vip", slot_hour=19,
                  elasticity=1.3, segment="weekday_night")
    assert calm.seats_price == calm.sensitivity_price
    assert busy.seats_price > busy.sensitivity_price
