"""
Yesterday's price for the same hall and slot, for the day-to-day change rule.

The knowledge base limits how far a showtime's price may move from the same
hall and slot the day before (proposal: |price change| <= limit). Before the
IDSS went live the chain charged its fixed list price, so that is "yesterday"
for the first demo day.
"""

from __future__ import annotations

from datetime import date, time, timedelta

from cinema_idss.config import demo_today
from cinema_idss.simulation.cinema import base_price
from cinema_idss.storage.db import get_showtime_price


def slot_time(slot: str) -> time:
    """'19:00' or '1900' -> time(19, 0)."""
    digits = slot.replace(":", "")
    return time(int(digits[:2]), int(digits[2:]))


def previous_day_price(showtime_id: str, hall_type: str) -> float | None:
    """Approved price of the same hall and slot yesterday, or the list price before go-live."""
    day, hall_id, slot = showtime_id.split("_")
    yesterday: date = date.fromisoformat(day) - timedelta(days=1)
    record = get_showtime_price(f"{yesterday.isoformat()}_{hall_id}_{slot}")
    if record and record.get("approved_price") is not None:
        return float(record["approved_price"])
    if yesterday < demo_today():
        return float(base_price(hall_type, slot_time(slot)))
    return None
