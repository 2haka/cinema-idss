"""
The manager's pricing board covers every date a customer can book, and shows each film.

A customer can see prices for the whole booking window, so the manager must be able to
open, review and set them for the same dates. Read-only: nothing here changes a price.
"""

from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).parent.parent
SHOWTIMES = ROOT / "data" / "generated" / "showtimes.parquet"


@pytest.fixture(scope="module")
def client() -> TestClient:
    if not SHOWTIMES.exists():
        pytest.skip("showtimes not generated (make data)")
    from cinema_idss.api.app import app
    return TestClient(app)


def test_board_spans_the_booking_window(client: TestClient) -> None:
    from cinema_idss.config import demo_config, demo_today
    days = int(demo_config()["booking_window_days"])
    data = client.get("/api/manager/board").json()

    assert data["today"] == str(demo_today())
    assert data["dates"][0] == str(demo_today())
    assert len(data["dates"]) == days


def test_board_shows_the_requested_date(client: TestClient) -> None:
    from cinema_idss.config import demo_config, demo_today
    last = demo_today() + timedelta(days=int(demo_config()["booking_window_days"]) - 1)
    data = client.get(f"/api/manager/board?date={last}").json()

    assert date.fromisoformat(data["date"]) == last
    assert data["cells"], "the last bookable day has showtimes"
    assert all(c["showtime_id"].startswith(str(last)) for c in data["cells"])


def test_board_cells_carry_film_details(client: TestClient) -> None:
    cells = client.get("/api/manager/board").json()["cells"]

    for key in ("poster_url", "vote_average", "vote_count", "genres"):
        assert all(key in c for c in cells), key
    assert any(c["vote_average"] > 0 for c in cells)
