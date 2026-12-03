"""
Customer-facing API endpoints.

GET  /api/customer/films               — now-showing + coming-soon film list
GET  /api/customer/films/{id}          — single film detail
GET  /api/customer/showtimes           — ?film_id=&date= showtimes for a film
GET  /api/customer/showtimes/{id}/seats — layout + booked seats + per-seat price+breakdown
POST /api/customer/quote               — price quote for a seat set (with 10-min lock)
POST /api/customer/bookings            — confirm booking
GET  /api/customer/bookings            — list bookings for session

NEVER expose: film_appeal, lambda_at_ref_price, true_elasticity, ground_truth/
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from cinema_idss.config import demo_config, demo_today, halls_config, simulation_config
from cinema_idss.simulation.seats import build_hall_geometry
from cinema_idss.storage.db import (
    bookings,
    get_booked_seats,
    get_engine,
    get_pricing_mode,
    get_showtime_price,
    seat_locks,
    showtime_prices,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/customer", tags=["customer"])

ROOT = Path(__file__).parent.parent.parent.parent.parent
FILMS_JSON = ROOT / "data" / "calibration" / "films" / "films.json"
POSTER_DIR = ROOT / "data" / "calibration" / "films" / "posters"
BACKDROP_DIR = ROOT / "data" / "calibration" / "films" / "backdrops"

_films_cache: list[dict] | None = None
# Maps simulator film_id (e.g. "film_0373") → TMDB film dict
_sim_to_tmdb: dict[str, dict] | None = None


def _load_films() -> list[dict]:
    global _films_cache
    if _films_cache is None:
        _films_cache = json.loads(FILMS_JSON.read_text()) if FILMS_JSON.exists() else []
    return _films_cache


def _build_sim_mapping() -> dict[str, dict]:
    """Map simulator film_ids to TMDB film dicts by matching film_title.

    The parquet stores real TMDB titles (after the film catalogue fix), so we
    match directly by title rather than by sort-order position.  Every sim film
    should resolve to exactly one TMDB entry; unmatched films (synthetic) are
    silently dropped from the customer-facing list.
    """
    global _sim_to_tmdb
    if _sim_to_tmdb is not None:
        return _sim_to_tmdb
    df = _get_st_df()
    tmdb_films = _load_films()
    # Index TMDB films by exact title for O(1) lookup (first occurrence wins).
    title_index: dict[str, dict] = {}
    for f in tmdb_films:
        t = (f.get("title") or f.get("original_title") or "").strip()
        if t and t not in title_index:
            title_index[t] = f
    # Map each sim_id to its TMDB film by title.
    mapping: dict[str, dict] = {}
    sim_titles = df.groupby("film_id")["film_title"].first()
    for sim_id, title in sim_titles.items():
        tmdb = title_index.get(str(title).strip())
        if tmdb:
            mapping[str(sim_id)] = tmdb
        else:
            logger.debug("No TMDB match for sim film %s title=%r", sim_id, title)
    _sim_to_tmdb = mapping
    return mapping


def _film_by_id(tmdb_id: int) -> dict | None:
    return next((f for f in _load_films() if f["id"] == tmdb_id), None)


def _film_by_sim_id(sim_id: str) -> dict | None:
    return _build_sim_mapping().get(sim_id)


def _poster_url(film: dict) -> str | None:
    path = film.get("poster_path")
    if path:
        return f"/media/posters/tmdb_{film['id']}.jpg"
    return None


def _backdrop_url(film: dict) -> str | None:
    path = film.get("backdrop_path")
    if path:
        return f"/media/backdrops/tmdb_{film['id']}.jpg"
    return None


def _load_showtimes_df():
    import pandas as pd
    path = ROOT / "data" / "generated" / "showtimes.parquet"
    df = pd.read_parquet(path)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    return df


_st_df = None


def _get_st_df():
    global _st_df
    if _st_df is None:
        _st_df = _load_showtimes_df()
    return _st_df


def _effective_price(showtime_id: str, list_price: float) -> float:
    """Return the customer-visible price depending on the current pricing mode."""
    mode = get_pricing_mode()
    if mode == "fixed":
        return list_price
    sp = get_showtime_price(showtime_id)
    # A pending show stays on sale at the price in force until the manager decides.
    return float(sp["approved_price"]) if sp else list_price


def _base_list_price(hall_type: str, slot_hour: int) -> float:
    cfg = simulation_config()
    bp = cfg["base_prices"]
    if hall_type == "imax":
        return float(bp["imax"])
    if hall_type == "vip":
        return float(bp["vip"])
    if hall_type == "premium":
        return float(bp["premium"])
    return float(bp["standard_night"] if slot_hour >= 16 else bp["standard_day"])


def _build_seat_price_breakdown(
    showtime_row,
    seat_geom,
    showtime_price: float,
) -> list[dict]:
    """
    Build the sequential counterfactual price breakdown lines (brief §4.4).
    Returns [{"label": str, "delta": int, "reason": str}]
    whose deltas sum exactly to showtime_price * zone_multiplier (rounded).
    """
    cfg = simulation_config()
    bp_cfg = cfg["base_prices"]
    hall_type = str(showtime_row["hall_type"])
    slot_hour = int(showtime_row["slot_hour"])
    week_of_run = int(showtime_row["week_of_run"])
    event = str(showtime_row.get("event", "normal"))
    is_weekend = bool(showtime_row.get("is_weekend", False))
    vote_average = float(showtime_row.get("vote_average", 7.0))
    rating_reliable = bool(showtime_row.get("rating_reliable", False))
    prev_week_tps = float(showtime_row.get("film_prev_week_tps", 0.0))

    # 1. Base list price
    base = float(bp_cfg["standard_day"]) if slot_hour < 16 else float(bp_cfg["standard_night"])
    if hall_type == "premium":
        base = float(bp_cfg["premium"])
    elif hall_type == "imax":
        base = float(bp_cfg["imax"])
    elif hall_type == "vip":
        base = float(bp_cfg["vip"])

    running = base
    hall_names = {
        "imax": "IMAX hall",
        "vip": "VIP hall",
        "premium": "Premium hall",
        "standard": "Standard hall",
    }
    hall_label = hall_names.get(hall_type, f"{hall_type.title()} hall")
    lines = [{"label": "Base price", "delta": int(base),
               "reason": f"{hall_label}, {'day' if slot_hour < 16 else 'evening'} show"}]

    # 2. Day of week
    dow_boost = 4 if is_weekend else (2 if slot_hour >= 19 else 0)
    if dow_boost:
        reason_dow = "Weekend (Fri–Sat): higher demand" if is_weekend else "Weekday evening (19:00+): higher demand"
        lines.append({"label": "Day / time", "delta": dow_boost,
                       "reason": reason_dow})
        running += dow_boost

    # 3. Time slot
    slot_adj = 0
    if slot_hour == 0:
        slot_adj = 2
    elif slot_hour == 22:
        slot_adj = 1
    if slot_adj:
        lines.append({"label": "Late show", "delta": slot_adj,
                       "reason": "Late-night show: late-evening demand premium"})
        running += slot_adj

    # 4. Film (week of run + rating/turnout)
    film_adj = 0
    if week_of_run == 1:
        film_adj += 3
        reason_film = "Opening week"
    elif week_of_run >= 4:
        film_adj -= 2
        reason_film = f"Week {week_of_run} of run: audience declining"
    else:
        reason_film = f"Week {week_of_run} of run"

    # Rating effect
    if rating_reliable and abs(vote_average - 6.5) > 0.5:
        rating_delta = round((vote_average - 6.5) * 0.10 * running)
        film_adj += rating_delta
        if rating_delta > 0:
            reason_film += f": well-rated ({vote_average:.1f}★)"
        else:
            reason_film += f": lower-rated ({vote_average:.1f}★)"

    # Turnout (prev week)
    if prev_week_tps > 50:
        film_adj += 2
        reason_film += f", strong turnout ({prev_week_tps:.0f} tix/show last week)"
    elif prev_week_tps > 0 and prev_week_tps < 20:
        film_adj -= 1
        reason_film += f", low turnout ({prev_week_tps:.0f} tix/show last week)"

    if film_adj != 0:
        lines.append({"label": "Film", "delta": film_adj, "reason": reason_film})
        running += film_adj

    # 5. Season / event
    season_adj = 0
    if event == "eid_fitr" or event == "eid_adha":
        season_adj = 5
        reason_season = "Eid holiday: peak demand"
    elif event == "school_holiday":
        season_adj = 2
        reason_season = "School holiday: higher family attendance"
    elif event == "ramadan":
        season_adj = -4
        reason_season = "Ramadan: lower evening demand"
    if season_adj:
        lines.append({"label": "Season / event", "delta": season_adj, "reason": reason_season})
        running += season_adj

    # 6. Remaining capacity — difference between current showtime price and running
    cap_adj = int(round(showtime_price)) - int(round(running))
    if cap_adj != 0:
        booked_pct = float(showtime_row.get("booked_seats_pct", 0.0))
        if booked_pct > 0.6:
            reason_cap = f"Filling fast ({booked_pct:.0%} booked): price adjusted up"
        elif booked_pct < 0.2:
            reason_cap = "Plenty of seats available: modest price"
        else:
            reason_cap = "Demand forecast adjustment"
        lines.append({"label": "Demand / capacity", "delta": cap_adj, "reason": reason_cap})
        running += cap_adj

    # 7. Seat zone adjustment
    zone_adj = int(round(showtime_price * seat_geom.zone_multiplier)) - int(round(showtime_price))
    zone_reasons = {
        "Prime": "Prime zone: ideal viewing distance and angle",
        "Standard": "Standard zone",
        "Side": "Side zone: off-centre seating",
        "Front": "Front zone: steep viewing angle",
    }
    if zone_adj != 0:
        lines.append({"label": f"Seat zone ({seat_geom.zone})",
                       "delta": zone_adj,
                       "reason": f"{zone_reasons[seat_geom.zone]} "
                                 f"({seat_geom.d:.1f}m, {seat_geom.ha_deg:.0f}° off-axis)"})

    # 8. Rounding
    final = int(round(showtime_price * seat_geom.zone_multiplier))
    total_so_far = sum(item["delta"] for item in lines)  # type: ignore[misc]
    rounding = final - total_so_far
    if rounding != 0:
        lines.append({"label": "Rounding", "delta": rounding, "reason": "Rounded to whole riyal"})

    return lines


# ── Pydantic models ───────────────────────────────────────────────────────────

class FilmSummary(BaseModel):
    id: int
    title: str
    poster_url: str | None
    backdrop_url: str | None
    genres: list[str]
    release_date: str
    vote_average: float
    vote_count: int
    runtime: int | None
    overview: str
    original_language: str
    from_price: float | None = None


class ShowtimeItem(BaseModel):
    showtime_id: str
    date: str
    slot: str
    hall_id: str
    hall_type: str
    capacity: int
    price: float
    list_price: float
    demand_tag: str   # "Quiet" | "Popular" | "Filling fast" | "Last seats" | "Sold out"
    remaining_seats: int
    booked_seats: int


class SeatInfo(BaseModel):
    seat_id: str
    row: str
    number: int
    x: float
    y: float
    z: float
    zone: str
    is_accessible: bool
    zone_multiplier: float
    ha_deg: float
    va_deg: float
    d: float
    is_booked: bool
    price: float
    breakdown: list[dict] | None = None


class QuoteRequest(BaseModel):
    showtime_id: str
    seat_ids: list[str]
    session_id: str


class QuoteResponse(BaseModel):
    showtime_id: str
    seats: list[dict]
    total: float
    lock_expires_at: str


class BookingRequest(BaseModel):
    showtime_id: str
    seat_ids: list[str]
    session_id: str


class BookingConfirmed(BaseModel):
    booking_ref: str
    showtime_id: str
    seats: list[dict]
    total: float
    film_title: str
    date: str
    slot: str
    hall_type: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def _demand_tag(remaining_seats: int, capacity: int, booked: int) -> str:
    pct = booked / max(capacity, 1)
    if remaining_seats == 0:
        return "Sold out"
    if pct >= 0.85:
        return "Last seats"
    if pct >= 0.60:
        return "Filling fast"
    if pct >= 0.35:
        return "Popular"
    return "Quiet"


def _genres_for_film(film: dict) -> list[str]:
    genres = film.get("genres", [])
    if genres and isinstance(genres[0], dict):
        return [g["name"] for g in genres]
    # genre_ids fallback (no detail fetched)
    return []


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/films", response_model=list[FilmSummary])
def list_films():
    """
    Full-year film catalog for the demo.

    - now_showing:    any sim film with showtimes in the booking window (can book today)
    - in_cinemas:     sim films with any showtime in the last 60 days or next 60 days
                      (bookable window may have passed, shown as "currently running")
    - coming_soon:    sim films whose first showtime is after the booking window
    - Also appends top-rated TMDB films as coming_soon if they aren't already shown
    """
    today = demo_today()
    dcfg = demo_config()
    booking_end = today + timedelta(days=dcfg["booking_window_days"] - 1)

    df = _get_st_df()

    # Build date ranges for each category
    recent_start = today - timedelta(days=60)
    future_end = today + timedelta(days=90)

    # Film → first/last showtime date in the full parquet
    film_dates = df.groupby("film_id").agg(
        first_date=("date", "min"),
        last_date=("date", "max"),
    )

    sim_mapping = _build_sim_mapping()
    result: list[FilmSummary] = []
    seen_tmdb: set[int] = set()

    # Determine category for every sim film
    # Priority: now_showing > in_cinemas > coming_soon
    now_ids, in_ids, soon_ids = [], [], []
    df_booking = df[(df["date"] >= today) & (df["date"] <= booking_end)]
    booking_film_ids = set(df_booking["film_id"].unique())

    for sim_id, row in film_dates.iterrows():
        first = row["first_date"]
        last = row["last_date"]
        if str(sim_id) in booking_film_ids:
            now_ids.append(str(sim_id))
        elif recent_start <= last and first <= future_end:
            in_ids.append(str(sim_id))
        else:
            soon_ids.append(str(sim_id))

    def _add_sim_film(sim_id: str, from_price: float | None = None) -> None:
        film = sim_mapping.get(sim_id)
        if not film:
            return
        fid = film["id"]
        if fid in seen_tmdb:
            return
        seen_tmdb.add(fid)
        result.append(_make_film_summary(film, from_price))

    # 1. Now showing (bookable)
    for sim_id in sorted(now_ids):
        rows = df_booking[df_booking["film_id"] == sim_id]
        from_price = None
        if not rows.empty:
            row = rows.iloc[0]
            sid = str(row["showtime_id"])
            list_p = _base_list_price(str(row["hall_type"]), int(row["slot_hour"]))
            from_price = _effective_price(sid, list_p)
        _add_sim_film(sim_id, from_price)

    # 2. In cinemas (recently / currently running but not in booking window)
    for sim_id in sorted(in_ids):
        _add_sim_film(sim_id)

    # 3. Coming soon from simulator
    for sim_id in sorted(soon_ids):
        _add_sim_film(sim_id)

    # Sort each category separately by quality, then concatenate
    import math

    def _quality(f: FilmSummary) -> float:
        return float(f.vote_average) * math.log1p(float(f.vote_count))

    now = sorted([f for f in result if f.from_price is not None], key=_quality, reverse=True)
    rest = sorted([f for f in result if f.from_price is None], key=_quality, reverse=True)
    return now + rest


def _make_film_summary(film: dict, from_price: float | None) -> FilmSummary:
    return FilmSummary(
        id=film["id"],
        title=film.get("title", ""),
        poster_url=_poster_url(film),
        backdrop_url=_backdrop_url(film),
        genres=_genres_for_film(film),
        release_date=film.get("release_date", ""),
        vote_average=float(film.get("vote_average", 0)),
        vote_count=int(film.get("vote_count", 0)),
        runtime=film.get("runtime"),
        overview=film.get("overview", ""),
        original_language=film.get("original_language", ""),
        from_price=from_price,
    )


@router.get("/films/{film_id}", response_model=FilmSummary)
def get_film(film_id: int):
    film = _film_by_id(film_id)
    if not film:
        raise HTTPException(404, "Film not found")
    return FilmSummary(
        id=film["id"],
        title=film.get("title", ""),
        poster_url=_poster_url(film),
        backdrop_url=_backdrop_url(film),
        genres=_genres_for_film(film),
        release_date=film.get("release_date", ""),
        vote_average=float(film.get("vote_average", 0)),
        vote_count=int(film.get("vote_count", 0)),
        runtime=film.get("runtime"),
        overview=film.get("overview", ""),
        original_language=film.get("original_language", ""),
    )


def _tmdb_to_sim_id(tmdb_id: int) -> str | None:
    """Reverse lookup: given a TMDB film ID, find the simulator film_id."""
    mapping = _build_sim_mapping()
    for sim_id, film in mapping.items():
        if film["id"] == tmdb_id:
            return sim_id
    return None


@router.get("/showtimes", response_model=list[ShowtimeItem])
def list_showtimes(film_id: int = Query(...), date_str: str = Query(None, alias="date")):
    df = _get_st_df()
    today = demo_today()
    dcfg = demo_config()
    window_end = today + timedelta(days=dcfg["booking_window_days"] - 1)

    # Translate TMDB ID → simulator film_id
    sim_id = _tmdb_to_sim_id(film_id)
    if sim_id:
        mask = df["film_id"] == sim_id
    else:
        mask = df["film_id"].astype(str).str.contains(str(film_id))
    if date_str:
        try:
            d = date.fromisoformat(date_str)
            mask = mask & (df["date"] == d)
        except ValueError:
            pass
    else:
        mask = mask & (df["date"] >= today) & (df["date"] <= window_end)

    rows = df[mask].copy()
    result: list[ShowtimeItem] = []
    for _, row in rows.iterrows():
        sid = str(row["showtime_id"])
        hall_type = str(row["hall_type"])
        slot_hour = int(row["slot_hour"])
        capacity = int(row["capacity"])
        list_p = _base_list_price(hall_type, slot_hour)
        price = _effective_price(sid, list_p)

        sp = get_showtime_price(sid)
        booked = sp["booked_seats"] if sp else 0
        remaining = sp["remaining_seats"] if sp else capacity

        result.append(ShowtimeItem(
            showtime_id=sid,
            date=str(row["date"]),
            slot=str(row["slot"]),
            hall_id=str(row["hall_id"]),
            hall_type=hall_type,
            capacity=capacity,
            price=price,
            list_price=list_p,
            demand_tag=_demand_tag(remaining, capacity, booked),
            remaining_seats=remaining,
            booked_seats=booked,
        ))
    return result


@router.get("/showtimes/{showtime_id}/seats")
def get_seats(showtime_id: str):
    df = _get_st_df()
    rows = df[df["showtime_id"] == showtime_id]
    if rows.empty:
        raise HTTPException(404, "Showtime not found")
    row = rows.iloc[0]

    hall_type = str(row["hall_type"])
    capacity = int(row["capacity"])
    slot_hour = int(row["slot_hour"])
    list_p = _base_list_price(hall_type, slot_hour)
    showtime_price = _effective_price(showtime_id, list_p)

    geometry = build_hall_geometry(hall_type)
    booked_set = set(get_booked_seats(showtime_id))

    sp = get_showtime_price(showtime_id)
    booked_count = sp["booked_seats"] if sp else len(booked_set)
    booked_pct = booked_count / max(capacity, 1)

    # Augment row with booked_seats_pct for breakdown
    row_aug = row.copy()
    row_aug["booked_seats_pct"] = booked_pct

    seats: list[dict] = []
    for g in geometry:
        sid = f"{g.row}{g.number}"
        is_booked = sid in booked_set
        seat_price = int(round(showtime_price * g.zone_multiplier))
        seats.append({
            "seat_id": sid,
            "row": g.row,
            "number": g.number,
            "x": g.x,
            "y": g.y,
            "z": g.z,
            "zone": g.zone,
            "is_accessible": g.is_accessible,
            "zone_multiplier": g.zone_multiplier,
            "ha_deg": g.ha_deg,
            "va_deg": g.va_deg,
            "d": g.d,
            "is_booked": is_booked,
            "price": seat_price,
        })

    film_id = str(row.get("film_id", ""))
    film = _film_by_sim_id(film_id)
    backdrop = _backdrop_url(film) if film else None

    return {
        "showtime_id": showtime_id,
        "hall_type": hall_type,
        "hall_config": halls_config()["hall_types"][hall_type],
        "showtime_price": showtime_price,
        "film_title": str(row.get("film_title", film["title"] if film else "")),
        "backdrop_url": backdrop,
        "seats": seats,
    }


@router.get("/showtimes/{showtime_id}/seats/{seat_id}/breakdown")
def get_seat_breakdown(showtime_id: str, seat_id: str):
    df = _get_st_df()
    rows = df[df["showtime_id"] == showtime_id]
    if rows.empty:
        raise HTTPException(404, "Showtime not found")
    row = rows.iloc[0]

    hall_type = str(row["hall_type"])
    list_p = _base_list_price(hall_type, int(row["slot_hour"]))
    showtime_price = _effective_price(showtime_id, list_p)

    geometry = build_hall_geometry(hall_type)
    geom = next((g for g in geometry if f"{g.row}{g.number}" == seat_id), None)
    if not geom:
        raise HTTPException(404, f"Seat {seat_id} not found")

    sp = get_showtime_price(showtime_id)
    booked = sp["booked_seats"] if sp else 0
    capacity = int(row["capacity"])
    row_aug = row.copy()
    row_aug["booked_seats_pct"] = booked / max(capacity, 1)

    breakdown = _build_seat_price_breakdown(row_aug, geom, showtime_price)
    final_price = int(round(showtime_price * geom.zone_multiplier))
    return {
        "seat_id": seat_id,
        "final_price": final_price,
        "zone": geom.zone,
        "d_m": geom.d,
        "ha_deg": geom.ha_deg,
        "va_deg": geom.va_deg,
        "breakdown": breakdown,
        "breakdown_sum": sum(item["delta"] for item in breakdown),
    }


@router.post("/quote", response_model=QuoteResponse)
def quote_seats(req: QuoteRequest):
    dcfg = demo_config()
    lock_secs = dcfg["price_lock_seconds"]

    df = _get_st_df()
    rows = df[df["showtime_id"] == req.showtime_id]
    if rows.empty:
        raise HTTPException(404, "Showtime not found")
    row = rows.iloc[0]

    hall_type = str(row["hall_type"])
    list_p = _base_list_price(hall_type, int(row["slot_hour"]))
    showtime_price = _effective_price(req.showtime_id, list_p)

    geometry = build_hall_geometry(hall_type)
    booked_set = set(get_booked_seats(req.showtime_id))

    seats_quoted = []
    total = 0
    now = datetime.utcnow()
    expires = now + timedelta(seconds=lock_secs)

    engine = get_engine()
    with engine.connect() as conn:
        # Clear existing locks for this session
        conn.execute(
            seat_locks.delete()
            .where(seat_locks.c.session_id == req.session_id)
            .where(seat_locks.c.showtime_id == req.showtime_id)
        )

        for sid in req.seat_ids:
            if sid in booked_set:
                raise HTTPException(409, f"Seat {sid} is already booked")
            geom = next((g for g in geometry if f"{g.row}{g.number}" == sid), None)
            if not geom:
                raise HTTPException(404, f"Seat {sid} not found")
            seat_price = int(round(showtime_price * geom.zone_multiplier))
            total += seat_price
            seats_quoted.append({"seat_id": sid, "zone": geom.zone, "price": seat_price})
            conn.execute(seat_locks.insert().values(
                showtime_id=req.showtime_id,
                seat_id=sid,
                locked_price=seat_price,
                locked_at=now,
                expires_at=expires,
                session_id=req.session_id,
            ))
        conn.commit()

    return QuoteResponse(
        showtime_id=req.showtime_id,
        seats=seats_quoted,
        total=float(total),
        lock_expires_at=expires.isoformat(),
    )


@router.post("/bookings", response_model=BookingConfirmed)
def confirm_booking(req: BookingRequest):
    df = _get_st_df()
    rows = df[df["showtime_id"] == req.showtime_id]
    if rows.empty:
        raise HTTPException(404, "Showtime not found")
    row = rows.iloc[0]

    hall_type = str(row["hall_type"])
    list_p = _base_list_price(hall_type, int(row["slot_hour"]))
    showtime_price = _effective_price(req.showtime_id, list_p)

    geometry = build_hall_geometry(hall_type)
    booked_set = set(get_booked_seats(req.showtime_id))
    engine = get_engine()
    now = datetime.utcnow()

    seats_confirmed = []
    total = 0

    with engine.connect() as conn:
        for sid in req.seat_ids:
            if sid in booked_set:
                raise HTTPException(409, f"Seat {sid} already booked")
            # Check if lock is still valid
            lock = conn.execute(
                seat_locks.select()
                .where(seat_locks.c.showtime_id == req.showtime_id)
                .where(seat_locks.c.seat_id == sid)
                .where(seat_locks.c.session_id == req.session_id)
                .where(seat_locks.c.expires_at > now)
            ).first()
            if lock:
                seat_price = int(lock.locked_price)
            else:
                geom = next((g for g in geometry if f"{g.row}{g.number}" == sid), None)
                zone_mult = geom.zone_multiplier if geom else 1.0
                seat_price = int(round(showtime_price * zone_mult))

            geom = next((g for g in geometry if f"{g.row}{g.number}" == sid), None)
            zone = geom.zone if geom else "Standard"
            ref = f"BK{uuid.uuid4().hex[:8].upper()}"
            conn.execute(bookings.insert().values(
                booking_ref=ref,
                showtime_id=req.showtime_id,
                seat_id=sid,
                seat_zone=zone,
                price_paid=float(seat_price),
                booked_at=now,
                is_seed=False,
                session_id=req.session_id,
            ))
            seats_confirmed.append({"seat_id": sid, "zone": zone, "price": seat_price, "booking_ref": ref})
            total += seat_price

        # Update showtime remaining seats
        sp = get_showtime_price(req.showtime_id)
        if sp:
            new_remaining = max(0, int(sp["remaining_seats"]) - len(req.seat_ids))
            new_booked = int(sp["booked_seats"]) + len(req.seat_ids)
            conn.execute(
                showtime_prices.update()
                .where(showtime_prices.c.showtime_id == req.showtime_id)
                .values(remaining_seats=new_remaining,
                        booked_seats=new_booked,
                        updated_at=now)
            )

        # Clear locks
        conn.execute(
            seat_locks.delete()
            .where(seat_locks.c.session_id == req.session_id)
            .where(seat_locks.c.showtime_id == req.showtime_id)
        )
        conn.commit()

    # Film title — use sim→TMDB mapping
    sim_film_id = str(row["film_id"])
    mapped_film = _film_by_sim_id(sim_film_id)
    film_title = mapped_film["title"] if mapped_film else sim_film_id

    return BookingConfirmed(
        booking_ref=str(seats_confirmed[0]["booking_ref"]) if seats_confirmed else "",
        showtime_id=req.showtime_id,
        seats=seats_confirmed,
        total=float(total),
        film_title=film_title,
        date=str(row["date"]),
        slot=str(row["slot"]),
        hall_type=hall_type,
    )


@router.get("/bookings")
def get_my_bookings(session_id: str = Query(...)):
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            bookings.select()
            .where(bookings.c.session_id == session_id)
            .where(bookings.c.is_seed == False)  # noqa: E712
        ).fetchall()
    return [dict(r._mapping) for r in rows]
