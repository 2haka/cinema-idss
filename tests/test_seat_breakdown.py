"""
The customer's seat breakdown and the manager's "why this price" page tell one story.

Every line of the customer breakdown must come from the shared explainer (no fixed
display numbers), the lines must add up to the seat price, and a gap between the price
on sale and today's recommendation must appear as its own "Manager decision" line.
"""

from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
LIVE_MODELS = ROOT / "models" / "live"


@pytest.fixture(scope="module")
def demo_showtime() -> tuple[str, pd.Series]:
    if not (LIVE_MODELS / "forecaster.joblib").exists():
        pytest.skip("live models not trained (make train)")
    from cinema_idss.api.routers import customer
    df = customer._get_st_df()
    from cinema_idss.config import demo_today
    window = df[df["date"] >= demo_today()]
    if window.empty:
        pytest.skip("no showtimes in the demo window")
    row = window[window["hall_type"] == "imax"].iloc[0]
    return str(row["showtime_id"]), row


def _breakdown(row: pd.Series, price: float, record: dict | None) -> list[dict]:
    from cinema_idss.api.routers import customer
    from cinema_idss.simulation.seats import build_hall_geometry
    geom = build_hall_geometry(str(row["hall_type"]))[0]
    return customer._build_seat_price_breakdown(row, geom, price, record), geom


def test_breakdown_follows_the_manager_story(demo_showtime, monkeypatch) -> None:
    from cinema_idss.api.routers import customer
    from cinema_idss.explain.showtime_explainer import explain_showtime
    _, row = demo_showtime
    monkeypatch.setattr(customer, "get_pricing_mode", lambda: "idss")
    steps = explain_showtime(row).story.steps
    recommended = steps[-1]["price"]
    lines, geom = _breakdown(row, recommended, {"status": "approved"})

    assert [ln["label"] for ln in lines[:4]] == [s["label"] for s in steps]
    assert lines[0]["delta"] == steps[0]["price"]
    assert [ln["delta"] for ln in lines[1:4]] == [s["delta"] for s in steps[1:]]
    assert not any(ln["label"] == "Manager decision" for ln in lines)
    assert sum(ln["delta"] for ln in lines) == round(recommended * geom.zone_multiplier)


def test_override_gets_its_own_line(demo_showtime, monkeypatch) -> None:
    from cinema_idss.api.routers import customer
    from cinema_idss.explain.showtime_explainer import explain_showtime
    _, row = demo_showtime
    monkeypatch.setattr(customer, "get_pricing_mode", lambda: "idss")
    recommended = explain_showtime(row).story.steps[-1]["price"]
    on_sale = recommended + 4
    record = {"status": "overridden", "override_reason": "Premiere event"}
    lines, geom = _breakdown(row, on_sale, record)

    decision = [ln for ln in lines if ln["label"] == "Manager decision"]
    assert len(decision) == 1 and decision[0]["delta"] == 4
    assert "Premiere event" in decision[0]["reason"]
    assert sum(ln["delta"] for ln in lines) == round(on_sale * geom.zone_multiplier)


def test_fixed_mode_shows_only_the_base_price(demo_showtime, monkeypatch) -> None:
    from cinema_idss.api.routers import customer
    _, row = demo_showtime
    monkeypatch.setattr(customer, "get_pricing_mode", lambda: "fixed")
    list_price = customer._base_list_price(str(row["hall_type"]), int(row["slot_hour"]))
    lines, geom = _breakdown(row, list_price, None)

    assert lines[0]["label"] == "Base price" and lines[0]["delta"] == list_price
    assert all(ln["label"] in {"Base price"} or ln["label"].startswith("Seat zone") for ln in lines)
    assert sum(ln["delta"] for ln in lines) == round(list_price * geom.zone_multiplier)
