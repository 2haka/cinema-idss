"""
Seed the demo database.

For every showtime in the booking window (DEMO_TODAY + 14 days):
1. Compute the IDSS recommended price using the live optimizer.
2. Pre-book seats from each show's simulated final demand and a booking curve
   (config/demo.yaml): shows today are mostly booked, shows two weeks out barely.
   Seats cluster in groups of 2-4, centre-biased.
3. Write showtime_prices and bookings to SQLite.
4. Approve most showtimes; leave ~10% as "pending" for manager demo.

Run with: python scripts/seed_demo.py   (or via make demo)
Reset:    python scripts/seed_demo.py --reset
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

from cinema_idss.config import demo_config, demo_today  # noqa: E402
from cinema_idss.simulation.seats import build_hall_geometry  # noqa: E402
from cinema_idss.storage.db import (  # noqa: E402
    bookings,
    decision_log,
    demo_state,
    get_engine,
    set_pricing_mode,
    showtime_prices,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

SEED = 42


def _load_showtimes_df() -> pd.DataFrame:
    path = ROOT / "data" / "generated" / "showtimes.parquet"
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


def _load_optimizer():
    from cinema_idss.optimization.optimizer import compute_recommended_price
    return compute_recommended_price


def _booked_so_far(final_tickets: int, offset_days: int, capacity: int,
                   rng: np.random.Generator) -> int:
    """Seats already sold today for a show whose simulated final sales are final_tickets."""
    curve = demo_config()["booking_curve"]
    share = float(curve["same_day_share"]) * float(np.exp(-offset_days / float(curve["booking_decay_days"])))
    return min(int(rng.binomial(max(final_tickets, 0), min(share, 1.0))), capacity)


def _pick_clustered_seats(geometry, n_to_book: int, rng: np.random.Generator,
                           already_booked: set[str]) -> list[str]:
    """
    Pick n_to_book seats in clusters of 2-4, centre-biased.
    Returns seat_ids like ["C7", "C8", ...].
    """
    # Sort seats by proximity to the ideal viewing zone (Prime first, then centre columns)
    def _score(g):
        zone_prio = {"Prime": 0, "Standard": 1, "Side": 2, "Front": 3}
        return (zone_prio[g.zone], abs(g.x))  # prefer centre

    available = [g for g in geometry if f"{g.row}{g.number}" not in already_booked]
    available.sort(key=_score)

    # Group by row for clustering
    by_row: dict[str, list] = {}
    for g in available:
        by_row.setdefault(g.row, []).append(g)

    picked: list[str] = []
    attempts = 0
    while len(picked) < n_to_book and attempts < 200:
        attempts += 1
        if not by_row:
            break
        # Pick a row (weighted toward centre rows)
        rows = list(by_row.keys())
        # Weight: row index near middle of list gets higher weight
        mid = len(rows) / 2
        weights = np.array([1.0 / (1 + abs(i - mid) * 0.3) for i in range(len(rows))])
        weights /= weights.sum()
        chosen_row = rng.choice(rows, p=weights)

        seats_in_row = by_row[chosen_row]
        if not seats_in_row:
            del by_row[chosen_row]
            continue

        # Group size 2-4
        group_size = min(int(rng.choice([2, 2, 3, 4])), n_to_book - len(picked), len(seats_in_row))
        # Find a contiguous block (sorted by number)
        seats_in_row.sort(key=lambda g: g.number)
        # Try random starting positions
        start = rng.integers(0, max(1, len(seats_in_row) - group_size + 1))
        block = seats_in_row[start:start + group_size]
        # Check contiguity
        if len(block) == group_size:
            nums = [g.number for g in block]
            # Allow aisle gap of 1
            if all(nums[i + 1] - nums[i] <= 2 for i in range(len(nums) - 1)):
                for g in block:
                    sid = f"{g.row}{g.number}"
                    if sid not in already_booked:
                        picked.append(sid)
                        already_booked.add(sid)
                # Remove picked seats from the pool
                remaining = [g for g in seats_in_row if f"{g.row}{g.number}" not in already_booked]
                if remaining:
                    by_row[chosen_row] = remaining
                else:
                    del by_row[chosen_row]

    return picked[:n_to_book]


def _compute_price(row: pd.Series, previous_day_price: float) -> float:
    """
    Optimizer price for a showtime. The forecast is the whole show's demand, so it is
    set against the hall's full capacity, as in the evaluation; seats already booked
    are part of that demand. Model errors propagate on purpose: a silent fallback to
    list prices once hid a missing model package behind a "seeded" demo.
    """
    from cinema_idss.knowledge.rules import load_rules
    from cinema_idss.models.elasticity import get_elasticity_for_segment, segment_for_showtime
    from cinema_idss.models.features import build_features
    from cinema_idss.models.forecasting import load_forecaster, predict_demand
    from cinema_idss.optimization.optimizer import optimize_price

    lam_forecast, _, _ = predict_demand(build_features(pd.DataFrame([row])), load_forecaster())
    week_of_run = int(row["week_of_run"])
    slot_hour = int(row["slot_hour"])
    d = row["date"] if hasattr(row["date"], "year") else row["date"].date()
    result = optimize_price(
        hall_type=str(row["hall_type"]),
        capacity=int(row["capacity"]),
        slot_hour=slot_hour,
        week_of_run=week_of_run,
        lambda_forecast=float(lam_forecast[0]),
        elasticity_estimate=get_elasticity_for_segment(
            segment_for_showtime(d, slot_hour, week_of_run)),
        previous_day_price=previous_day_price,
        rules=load_rules(),
    )
    return float(result.recommended_price)


def _list_price(row: pd.Series) -> float:
    from datetime import time as _time

    from cinema_idss.simulation.cinema import base_price
    h, m = str(row["slot"]).split(":")
    return float(base_price(str(row["hall_type"]), _time(int(h), int(m))))


def clear_demo_data(engine) -> None:
    """Back to the starting state: rehearsal bookings and decisions would confuse the demo."""
    with engine.connect() as conn:
        conn.execute(bookings.delete())
        conn.execute(decision_log.delete())
        conn.execute(showtime_prices.delete())
        conn.execute(demo_state.delete())
        conn.commit()
    logger.info("Demo data cleared.")


def _live_model_fingerprint() -> str:
    """Size and modification time of each live model file."""
    from cinema_idss.models.elasticity import elasticity_path
    from cinema_idss.models.forecasting import forecaster_path

    parts = []
    for path in (forecaster_path("live"), elasticity_path("live")):
        stat = path.stat()
        parts.append(f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}")
    return "|".join(parts)


def seed(reset: bool = False) -> None:
    dcfg = demo_config()
    today = demo_today()
    window = dcfg["booking_window_days"]
    window_end = today + timedelta(days=window - 1)

    logger.info("Demo today: %s  Booking window: %s to %s", today, today, window_end)

    df = _load_showtimes_df()
    df_window = df[
        (df["date"] >= today) & (df["date"] <= window_end)
    ].copy()

    if df_window.empty:
        logger.error(
            "No showtimes found in window %s – %s. "
            "Run 'make data' to regenerate with the extended simulation period.",
            today, window_end,
        )
        sys.exit(1)

    logger.info("Found %d showtimes in demo window.", len(df_window))

    engine = get_engine()

    # Check if already seeded and skip if not reset
    # The live models are part of the fingerprint: seeded prices are optimizer output, so
    # after a retrain they must be recomputed or the board and "why this price" disagree.
    seed_params = f"{today}:{window}:{len(df_window)}:{_live_model_fingerprint()}"
    seed_hash = hashlib.sha256(seed_params.encode()).hexdigest()[:16]

    if not reset:
        with engine.connect() as conn:
            state = conn.execute(demo_state.select()).first()
            if state and state.seed_hash == seed_hash:
                logger.info("Demo already seeded (hash=%s). Use --reset to reseed.", seed_hash)
                return

    clear_demo_data(engine)
    set_pricing_mode(dcfg["default_pricing_mode"])

    rng = np.random.default_rng(SEED)

    n_pending = max(1, int(len(df_window["showtime_id"].unique()) * float(dcfg["pending_share"])))
    pending_ids = set(
        rng.choice(df_window["showtime_id"].unique(),
                   size=min(n_pending, len(df_window["showtime_id"].unique())),
                   replace=False).tolist()
    )

    booking_rows: list[dict] = []
    price_rows: list[dict] = []
    global_booking_idx = 0

    # Price day by day so each hall and slot respects the day-to-day change limit;
    # the day before go-live charged the fixed list price.
    yesterday_price: dict[tuple[str, str], float] = {}
    for _, row in df_window.sort_values(["date", "hall_id", "slot"]).iterrows():
        sid = str(row["showtime_id"])
        hall_type = str(row["hall_type"])
        capacity = int(row["capacity"])
        date_obj = row["date"]
        offset_days = (date_obj - today).days

        # Build geometry for zone info
        geometry = build_hall_geometry(hall_type)

        n_seed_booked = _booked_so_far(int(row["tickets_sold"]), offset_days, capacity, rng)

        # Seed bookings
        already_booked: set[str] = set()
        seat_list = _pick_clustered_seats(geometry, n_seed_booked, rng, already_booked)
        remaining = capacity - len(seat_list)

        # Compute price
        list_p = _list_price(row)
        key = (str(row["hall_id"]), str(row["slot"]))
        rec_p = _compute_price(row, yesterday_price.get(key, list_p))
        status = "pending" if sid in pending_ids else "approved"
        # Until the manager approves, a pending show stays on sale at the price already
        # in force for its hall and slot, so it never jumps past the day-to-day limit.
        approved_p = rec_p if status == "approved" else yesterday_price.get(key, list_p)
        yesterday_price[key] = round(approved_p)

        price_rows.append({
            "showtime_id": sid,
            "approved_price": round(approved_p),
            "recommended_price": round(rec_p),
            "list_price": round(list_p),
            "status": status,
            "remaining_seats": remaining,
            "booked_seats": len(seat_list),
            "updated_at": datetime.utcnow(),
        })

        for seat_id_str in seat_list:
            geom = next((g for g in geometry if f"{g.row}{g.number}" == seat_id_str), None)
            zone = geom.zone if geom else "Standard"
            zone_mult = geom.zone_multiplier if geom else 1.0
            seat_price = round(approved_p * zone_mult)
            booking_rows.append({
                "booking_ref": f"SEED{global_booking_idx:08d}",
                "showtime_id": sid,
                "seat_id": seat_id_str,
                "seat_zone": zone,
                "price_paid": seat_price,
                "booked_at": datetime.utcnow() - timedelta(days=offset_days * 2),
                "is_seed": True,
                "session_id": None,
            })
            global_booking_idx += 1

    # Bulk insert
    with engine.connect() as conn:
        if price_rows:
            conn.execute(showtime_prices.insert(), price_rows)
        if booking_rows:
            conn.execute(bookings.insert(), booking_rows)
        # Record demo state
        conn.execute(demo_state.insert().values(
            id=1, seed_hash=seed_hash,
            seeded_at=datetime.utcnow(),
            demo_today=str(today),
        ))
        conn.commit()

    logger.info("Seeded %d showtime prices and %d bookings.", len(price_rows), len(booking_rows))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true",
                        help="Clear and re-seed all demo data")
    args = parser.parse_args()
    seed(reset=args.reset)


if __name__ == "__main__":
    main()
