"""
Simulation data generator.

Produces the full showtime dataset for 2025-01-01 to 2026-06-30:
  - data/generated/showtimes.parquet  (all columns, used for training)
  - data/generated/ground_truth/      (lambda, true elasticity — model-forbidden)

The historical pricing uses current-practice list prices plus simulated
bank-card promotions (10-25% of tickets at 50% off, random BOGO),
creating the price variation needed to identify elasticity.
"""

from __future__ import annotations

import logging
import random
from dataclasses import asdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from cinema_idss.config import data_dir, simulation_config
from cinema_idss.simulation.calendar import event_label, season_index
from cinema_idss.simulation.cinema import base_price, build_cinema, reference_price
from cinema_idss.simulation.demand import (
    compute_elasticity_for_showtime,
    lambda_unconstrained,
    tickets_sold,
)
from cinema_idss.simulation.films import Film, build_film_catalog
from cinema_idss.simulation.scheduler import schedule_films

logger = logging.getLogger(__name__)


def _effective_price_with_promotions(
    list_price: float,
    cfg: dict,
    rng: np.random.Generator,
    is_promo_week: bool,
) -> tuple[float, float]:
    """
    Return (revenue_price, effective_avg_price) under current-practice promotions.

    A random fraction of tickets are sold at 50% off (bank-card simulation).
    Revenue_price is what goes into the demand model (customers see list price,
    some get the promo). The effective average price records reality for training.
    """
    if is_promo_week:
        discount = float(cfg["promo_week_discount"])
        return list_price * (1 - discount), list_price * (1 - discount)

    promo_min = float(cfg["promo_ticket_fraction_min"])
    promo_max = float(cfg["promo_ticket_fraction_max"])
    promo_frac = rng.uniform(promo_min, promo_max)
    bogo_frac = float(cfg["bogo_fraction"])

    # Customers at the box office pay list_price; promo customers pay 50%.
    # BOGO: 2 tickets for price of 1, so avg per ticket = 0.5 * list_price.
    avg_price = (
        (1 - promo_frac - bogo_frac) * list_price
        + promo_frac * list_price * 0.5
        + bogo_frac * list_price * 0.5
    )
    return list_price, float(avg_price)


def generate_dataset(seed: int = 42) -> None:
    """
    Run the full simulation and write parquet files.

    Writes:
        data/generated/showtimes.parquet        — training data (no ground truth)
        data/generated/ground_truth/lambdas.parquet  — true lambdas
        data/generated/ground_truth/elasticities.parquet
    """
    cfg = simulation_config()
    sim_cfg = cfg["demand"]
    promo_cfg = cfg["pricing_history"]
    rating_min_count = int(sim_cfg.get("rating_reliable_min_vote_count", 100))

    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    start = date.fromisoformat(cfg["simulation_period"]["start"])
    end = date.fromisoformat(cfg["simulation_period"]["end"])

    cinema = build_cinema()
    films = build_film_catalog(start, end, seed=seed)

    rows: list[dict] = []
    gt_rows: list[dict] = []

    # Build film schedule: maps (date, hall_id, slot) → Film
    schedule = schedule_films(films, cinema, start, end, seed=seed)

    # Pre-compute promo weeks (chain-wide discount)
    promo_week_prob = float(promo_cfg["promo_week_probability"])
    all_weeks = []
    d = start
    while d <= end:
        all_weeks.append(d)
        d += timedelta(weeks=1)
    promo_weeks = {w for w in all_weeks if py_rng.random() < promo_week_prob}

    current = start
    while current <= end:
        is_promo_week = any(
            current >= pw and current < pw + timedelta(weeks=1)
            for pw in promo_weeks
        )
        event = event_label(current)
        season = season_index(current)

        for hall in cinema.halls:
            for slot in cinema.showtimes:
                key = (current, hall.hall_id, slot.strftime("%H:%M"))
                film = schedule.get(key)
                if film is None:
                    continue

                week_of_run = max(1, (current - film.release_date).days // 7 + 1)
                lp = base_price(hall.hall_type, slot)
                ref_p = reference_price(hall.hall_type)

                lam = lambda_unconstrained(
                    current, slot, film.appeal_score, week_of_run, hall.hall_type, rng,
                    vote_average=film.vote_average, vote_count=film.vote_count,
                )
                elasticity = compute_elasticity_for_showtime(current, slot, week_of_run)

                list_price, avg_price = _effective_price_with_promotions(
                    lp, promo_cfg, rng, is_promo_week
                )
                sold = tickets_sold(lam, avg_price, ref_p, elasticity, hall.capacity, rng)
                is_soldout = sold >= hall.capacity
                revenue = sold * avg_price

                # Lagged film performance (previous week tickets/show at this hall type)
                # We'll compute this in a post-processing pass for efficiency
                rows.append({
                    "showtime_id": f"{current}_{hall.hall_id}_{slot.strftime('%H%M')}",
                    "date": current,
                    "hall_id": hall.hall_id,
                    "hall_type": hall.hall_type,
                    "capacity": hall.capacity,
                    "slot": slot.strftime("%H:%M"),
                    "slot_hour": slot.hour,
                    "day_of_week": current.weekday(),
                    "is_weekend": int(current.weekday() in (4, 5)),
                    "month": current.month,
                    "year": current.year,
                    "event": event,
                    "season_index": season,
                    "film_id": film.film_id,
                    "film_title": film.title,
                    "origin": film.origin,
                    "genre": film.genre,
                    "runtime_minutes": film.runtime_minutes,
                    "release_date": film.release_date,
                    "week_of_run": week_of_run,
                    "days_since_release": (current - film.release_date).days,
                    "list_price": list_price,
                    "avg_price_paid": avg_price,
                    "price_relative_to_base": avg_price / ref_p,
                    "tickets_sold": sold,
                    "is_soldout": int(is_soldout),
                    "revenue": revenue,
                    "is_promo_week": int(is_promo_week),
                    "vote_average": film.vote_average,
                    "rating_reliable": int(film.vote_count >= rating_min_count),
                })

                gt_rows.append({
                    "showtime_id": f"{current}_{hall.hall_id}_{slot.strftime('%H%M')}",
                    "date": current,
                    "hall_id": hall.hall_id,
                    "slot": slot.strftime("%H:%M"),
                    "film_id": film.film_id,
                    "lambda_at_ref_price": lam,
                    "true_elasticity": elasticity,
                    "film_appeal": film.appeal_score,
                })

        current += timedelta(days=1)
        if (current - start).days % 60 == 0:
            logger.info("Simulated up to %s (%d rows so far)", current, len(rows))

    df = pd.DataFrame(rows)

    # Compute lagged film performance (previous 7 days tickets per show for the film)
    df = df.sort_values(["film_id", "date", "slot"])
    lagged = (
        df.groupby(["film_id", "date"])["tickets_sold"]
        .mean()
        .reset_index()
        .rename(columns={"tickets_sold": "film_prev_week_tps"})
    )
    lagged["date_plus_7"] = lagged["date"] + pd.Timedelta(days=7)
    df = df.merge(
        lagged[["film_id", "date_plus_7", "film_prev_week_tps"]].rename(
            columns={"date_plus_7": "date"}
        ),
        on=["film_id", "date"],
        how="left",
    )
    df["film_prev_week_tps"] = df["film_prev_week_tps"].fillna(0.0)

    out_dir = data_dir() / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)
    gt_dir = out_dir / "ground_truth"
    gt_dir.mkdir(parents=True, exist_ok=True)

    df.to_parquet(out_dir / "showtimes.parquet", index=False)

    gt_df = pd.DataFrame(gt_rows)
    gt_df.to_parquet(gt_dir / "lambdas.parquet", index=False)

    logger.info(
        "Dataset written: %d rows | soldout rate %.1f%% | avg tickets %.1f",
        len(df),
        df["is_soldout"].mean() * 100,
        df["tickets_sold"].mean(),
    )
    _write_calibration_report(df)


def _write_calibration_report(df: pd.DataFrame) -> None:
    """Write a brief calibration check to reports/results/calibration.csv."""
    cfg = simulation_config()
    months = df.groupby(["year", "month"]).agg(
        tickets=("tickets_sold", "sum"),
        revenue=("revenue", "sum"),
    ).reset_index()
    months["tpsd"] = df.groupby(["year", "month"]).apply(
        lambda g: g["tickets_sold"].sum() / (g["date"].nunique() * len(cfg["halls"]) * len(cfg["showtimes"]))
        if g["date"].nunique() > 0 else 0
    ).values

    out = data_dir().parent / "reports" / "results"
    out.mkdir(parents=True, exist_ok=True)
    months.to_csv(out / "calibration.csv", index=False)
    logger.info("Calibration report written to reports/results/calibration.csv")
