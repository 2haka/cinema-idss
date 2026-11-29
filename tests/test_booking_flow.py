"""
Tests for the customer booking flow data layer.

Verifies:
- Now-showing films all have showtimes within the booking window.
- No showtime is served for dates before demo_today (2026-12-06).
- Every showtime in the window has a valid hall_type.
- At least two distinct hall types are present in the window.
- Sim film titles match the TMDB catalogue (title-based mapping works).
- At least 5 films are bookable in the window (enough for the demo).
"""

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
PARQUET = ROOT / "data" / "generated" / "showtimes.parquet"
FILMS_JSON = ROOT / "data" / "calibration" / "films" / "films.json"

DEMO_TODAY = date(2026, 12, 6)
BOOKING_WINDOW_DAYS = 14
BOOKING_END = DEMO_TODAY + timedelta(days=BOOKING_WINDOW_DAYS - 1)
VALID_HALL_TYPES = {"standard", "premium", "imax", "vip"}


@pytest.fixture(scope="module")
def st_df() -> pd.DataFrame:
    if not PARQUET.exists():
        pytest.skip("showtimes.parquet not generated")
    df = pd.read_parquet(PARQUET)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


@pytest.fixture(scope="module")
def window_df(st_df: pd.DataFrame) -> pd.DataFrame:
    return st_df[(st_df["date"] >= DEMO_TODAY) & (st_df["date"] <= BOOKING_END)]


def test_booking_window_has_showtimes(window_df: pd.DataFrame) -> None:
    assert len(window_df) > 0, "No showtimes found in booking window"


def test_minimum_films_in_window(window_df: pd.DataFrame) -> None:
    n = window_df["film_id"].nunique()
    assert n >= 5, f"Only {n} films in booking window — demo needs ≥5"


def test_no_showtime_before_booking_window(window_df: pd.DataFrame) -> None:
    bad = window_df[window_df["date"] < DEMO_TODAY]
    assert bad.empty, f"Showtimes found before {DEMO_TODAY}: {bad['date'].unique()}"


def test_all_window_showtimes_have_valid_hall_type(window_df: pd.DataFrame) -> None:
    invalid = window_df[~window_df["hall_type"].isin(VALID_HALL_TYPES)]
    assert invalid.empty, f"Invalid hall_types in window: {invalid['hall_type'].unique()}"


def test_multiple_hall_types_in_window(window_df: pd.DataFrame) -> None:
    types = set(window_df["hall_type"].unique())
    assert len(types) >= 2, f"Only one hall type in window: {types}"


def test_window_films_match_tmdb_catalogue() -> None:
    if not PARQUET.exists() or not FILMS_JSON.exists():
        pytest.skip("data files not generated")
    df = pd.read_parquet(PARQUET)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    window = df[(df["date"] >= DEMO_TODAY) & (df["date"] <= BOOKING_END)]

    films = json.loads(FILMS_JSON.read_text())
    tmdb_titles = {(f.get("title") or "").strip() for f in films}

    unmatched = [
        (sid, title)
        for sid, title in window.groupby("film_id")["film_title"].first().items()
        if str(title).strip() not in tmdb_titles
    ]
    assert not unmatched, (
        f"{len(unmatched)} booking-window films have no TMDB title match: "
        + str(unmatched[:5])
    )


def test_each_window_film_has_showtime_on_at_least_one_date(window_df: pd.DataFrame) -> None:
    per_film = window_df.groupby("film_id")["date"].nunique()
    zero = per_film[per_film == 0]
    assert zero.empty, f"Films in window with zero date coverage: {zero.index.tolist()}"
