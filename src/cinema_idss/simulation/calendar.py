"""
Calendar helpers: season index, event flags, weekend detection.

All event date ranges come from config/calendar_events.yaml.
"""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

from cinema_idss.config import calendar_events_config, simulation_config


@lru_cache(maxsize=None)
def _build_event_map() -> dict[date, str]:
    """Pre-compute a mapping from date → event label for the full simulation period."""
    cfg = calendar_events_config()
    event_map: dict[date, str] = {}
    for event in cfg["events"]:
        start = date.fromisoformat(event["start"])
        end = date.fromisoformat(event["end"])
        label = event["label"]
        d = start
        while d <= end:
            # Ramadan takes priority; Eid takes priority over school holiday
            if d not in event_map or label in ("ramadan", "eid_fitr", "eid_adha"):
                event_map[d] = label
            d += timedelta(days=1)
    return event_map


def event_label(d: date) -> str:
    """Return the event label for a date, or 'normal'."""
    return _build_event_map().get(d, "normal")


def season_index(d: date) -> float:
    """
    Return the monthly seasonal demand index for a date.

    Calibrated to match 2025 monthly revenue from the Saudi Film Commission.
    """
    cfg = simulation_config()
    return float(cfg["demand"]["monthly_season_index"][d.month])


def is_weekend(d: date) -> bool:
    """Saudi weekend: Friday (weekday 4) and Saturday (weekday 5)."""
    return d.weekday() in (4, 5)


def is_thursday_night_slot(d: date, hour: int) -> bool:
    """Thursday night showtimes (19:00+) behave like weekend nights."""
    cfg = simulation_config()
    return d.weekday() == 3 and hour >= 19 and cfg.get("thursday_night_as_weekend", True)


def demand_segment(d: date, hour: int) -> str:
    """
    Classify a showtime into one of the four elasticity segments.

    Segments: weekday_day, weekday_night, weekend_night, opening_week
    (opening_week is applied separately by the demand model when week_of_run == 1).
    """
    weekend = is_weekend(d) or is_thursday_night_slot(d, hour)
    if weekend:
        return "weekend_night"
    if hour < 16:
        return "weekday_day"
    return "weekday_night"
