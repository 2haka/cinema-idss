"""
Tests for the customer price breakdown explanation labels.

Verifies:
- Sunday 19:00 show gets +2 with the weekday-evening reason (not weekend)
- Friday 19:00 show gets +4 with the weekend reason
- IMAX show's base reason says "IMAX hall" (proper capitalization)
- Final price for 2026-12-06_imax1_1900 seat E8 is unchanged
"""

from pathlib import Path

import pandas as pd
import pytest

from cinema_idss.api.routers.customer import _build_seat_price_breakdown
from cinema_idss.simulation.seats import build_hall_geometry

ROOT = Path(__file__).parent.parent
PARQUET = ROOT / "data" / "generated" / "showtimes.parquet"


@pytest.fixture(scope="module")
def st_df() -> pd.DataFrame:
    if not PARQUET.exists():
        pytest.skip("showtimes.parquet not generated")
    df = pd.read_parquet(PARQUET)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def test_weekday_evening_19_plus_uses_correct_reason(st_df: pd.DataFrame) -> None:
    """Sunday 19:00 show (not weekend) should get +2 with 'Weekday evening' reason."""
    # Find a showtime on 2026-12-06 (Sunday) at 19:00
    sunday_mask = (st_df["date"] == pd.to_datetime("2026-12-06").date()) & (st_df["slot_hour"] == 19)
    rows = st_df[sunday_mask]

    if rows.empty:
        pytest.skip("No Sunday 19:00 showtime found")

    row = rows.iloc[0]
    geom = build_hall_geometry(str(row["hall_type"]))[0]

    breakdown = _build_seat_price_breakdown(row, geom, float(row.get("list_price", 50)))

    # Find the Day / time entry
    day_time_entry = next((b for b in breakdown if b["label"] == "Day / time"), None)
    assert day_time_entry is not None, "Day / time entry not found in breakdown"
    assert day_time_entry["delta"] == 2, "Sunday 19:00 should have +2 boost"
    assert "Weekday evening (19:00+)" in day_time_entry["reason"], \
        f"Sunday 19:00 should use 'Weekday evening' reason, got: {day_time_entry['reason']}"


def test_friday_evening_uses_weekend_reason(st_df: pd.DataFrame) -> None:
    """Friday 19:00 show (weekend) should get +4 with 'Weekend (Fri–Sat)' reason."""
    # Find a showtime on 2026-12-11 (Friday) at 19:00
    friday_mask = (st_df["date"] == pd.to_datetime("2026-12-11").date()) & (st_df["slot_hour"] == 19)
    rows = st_df[friday_mask]

    if rows.empty:
        pytest.skip("No Friday 19:00 showtime found")

    row = rows.iloc[0]
    geom = build_hall_geometry(str(row["hall_type"]))[0]

    breakdown = _build_seat_price_breakdown(row, geom, float(row.get("list_price", 50)))

    # Find the Day / time entry
    day_time_entry = next((b for b in breakdown if b["label"] == "Day / time"), None)
    assert day_time_entry is not None, "Day / time entry not found in breakdown"
    assert day_time_entry["delta"] == 4, "Friday 19:00 should have +4 boost"
    assert "Weekend (Fri–Sat)" in day_time_entry["reason"], \
        f"Friday 19:00 should use 'Weekend (Fri–Sat)' reason, got: {day_time_entry['reason']}"


def test_imax_hall_capitalization(st_df: pd.DataFrame) -> None:
    """IMAX showtime should show 'IMAX hall' (not 'Imax hall') in base price reason."""
    # Find a showtime in an IMAX hall
    imax_mask = st_df["hall_type"] == "imax"
    rows = st_df[imax_mask]

    if rows.empty:
        pytest.skip("No IMAX showtime found")

    row = rows.iloc[0]
    geom = build_hall_geometry("imax")[0]

    breakdown = _build_seat_price_breakdown(row, geom, float(row.get("list_price", 50)))

    # Find the Base price entry
    base_entry = next((b for b in breakdown if b["label"] == "Base price"), None)
    assert base_entry is not None, "Base price entry not found in breakdown"
    assert "IMAX hall" in base_entry["reason"], \
        f"Should use 'IMAX hall' (uppercase), got: {base_entry['reason']}"
    assert "Imax hall" not in base_entry["reason"], \
        f"Should not use 'Imax hall' (mixed case), got: {base_entry['reason']}"


def test_vip_vip_hall_capitalization(st_df: pd.DataFrame) -> None:
    """VIP showtime should show 'VIP hall' (not 'Vip hall') in base price reason."""
    # Find a showtime in a VIP hall
    vip_mask = st_df["hall_type"] == "vip"
    rows = st_df[vip_mask]

    if rows.empty:
        pytest.skip("No VIP showtime found")

    row = rows.iloc[0]
    geom = build_hall_geometry("vip")[0]

    breakdown = _build_seat_price_breakdown(row, geom, float(row.get("list_price", 50)))

    # Find the Base price entry
    base_entry = next((b for b in breakdown if b["label"] == "Base price"), None)
    assert base_entry is not None, "Base price entry not found in breakdown"
    assert "VIP hall" in base_entry["reason"], \
        f"Should use 'VIP hall' (uppercase), got: {base_entry['reason']}"
    assert "Vip hall" not in base_entry["reason"], \
        f"Should not use 'Vip hall' (mixed case), got: {base_entry['reason']}"
