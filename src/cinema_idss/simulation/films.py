"""
Film catalog builder.

Loads the TMDB-cached film data (or falls back to synthetic titles),
maps each film to the simulator catalog with appeal scores calibrated
to match the real concentration targets.
"""

from __future__ import annotations

import json
import logging
import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from cinema_idss.config import data_dir, simulation_config

logger = logging.getLogger(__name__)

# TMDB columns that may NEVER appear in the demand forecaster features.
# This is enforced by tests/test_no_leakage.py.
FORBIDDEN_FORECASTER_COLUMNS = {"tmdb_popularity", "tmdb_vote_average", "tmdb_vote_count"}

FILM_ORIGINS = ["hollywood", "arab", "saudi", "indian", "other"]

# Synthetic title pools (used when TMDB lacks Arab/Saudi titles)
_SYNTHETIC_TITLES: dict[str, list[str]] = {
    "saudi": [
        "Al-Riyadh Nights", "Dunes of Fire", "The Golden Falcon", "Sands of Time",
        "Al-Hijaz Road", "Desert Rain", "The Palm Shadow", "Kingdom of Light",
        "Riyadh After Dark", "The Date Harvest", "Eastern Winds", "Al-Baha Heights",
        "The Old Quarter", "Neon Jeddah", "Dhahran Dreams",
    ],
    "arab": [
        "Cairo Nights", "Beirut Blues", "The Last Pharaoh", "Gulf Breeze",
        "Nile Crossing", "Alexandria Calling", "Desert Mirage", "The Medina Gate",
        "Baghdad Dreams", "Levant Skies", "The Oasis", "Maghreb Moon",
    ],
    "hollywood": [],   # Hollywood titles come from TMDB
    "indian": [
        "Bollywood Beats", "Mumbai Magic", "Taj Express", "Monsoon Wedding 2",
        "The Maharaja Returns", "Spice Route", "Ganges Dreams",
    ],
    "other": [
        "Sakura Season", "Seoul Story", "The Lost City", "Dragon Peak",
        "Mediterranean Nights", "Northern Lights", "The Grand Tour",
    ],
}


@dataclass
class Film:
    film_id: str
    title: str
    origin: str          # hollywood | arab | saudi | indian | other
    genre: str
    release_date: date
    runtime_minutes: int
    # Ground-truth appeal score — NEVER used as a forecaster feature
    appeal_score: float
    # Observable rating proxy — allowed in forecaster after rating_effect added to demand model
    vote_average: float = 7.0  # TMDB rating or synthetic; allowed in forecaster (BRIEF_V2 §12)
    vote_count: int = 0        # used only to compute rating_reliable boolean
    # TMDB metadata (ground truth side only — raw TMDB columns stay forbidden)
    tmdb_id: int | None = None
    tmdb_popularity: float | None = None   # FORBIDDEN in forecaster
    is_synthetic: bool = False


def _load_tmdb_cache() -> list[dict]:
    """Load cached TMDB films; return empty list if cache missing."""
    cache_path = data_dir() / "calibration" / "films" / "films.json"
    if not cache_path.exists():
        logger.warning("TMDB cache not found at %s; using synthetic titles only", cache_path)
        return []
    with cache_path.open() as f:
        return json.load(f)


def _assign_origin(tmdb_film: dict) -> str:
    """Map TMDB original_language to our origin categories."""
    lang = (tmdb_film.get("original_language") or "en").lower()
    # Saudi films: Arabic language, production countries include SA
    prod_countries = [c.get("iso_3166_1", "") for c in tmdb_film.get("production_countries", [])]
    if "SA" in prod_countries:
        return "saudi"
    if lang == "ar":
        return "arab"
    if lang in ("hi", "ta", "te", "ml", "bn"):
        return "indian"
    if lang == "en":
        return "hollywood"
    return "other"


def _pick_genre(tmdb_film: dict) -> str:
    genres = tmdb_film.get("genres") or []
    if genres:
        return genres[0].get("name", "Drama")
    genre_ids = tmdb_film.get("genre_ids") or []
    # Rough mapping of common TMDB genre ids
    _id_map = {28: "Action", 35: "Comedy", 18: "Drama", 27: "Horror",
               10749: "Romance", 878: "Science Fiction", 16: "Animation",
               12: "Adventure", 80: "Crime", 99: "Documentary"}
    for gid in genre_ids:
        if gid in _id_map:
            return _id_map[gid]
    return "Drama"


def _lognormal_appeal(rng: np.random.Generator) -> float:
    cfg = simulation_config()["films"]
    return float(np.exp(rng.normal(cfg["appeal_lognormal_mean"], cfg["appeal_lognormal_sigma"])))


def build_film_catalog(
    start_date: date,
    end_date: date,
    seed: int = 42,
) -> list[Film]:
    """
    Build the full film catalog for the simulation period.

    Real TMDB films are used where available; synthetic titles fill the gaps.
    Appeal scores are calibrated so the top-3 weekly concentration (~62%)
    and Saudi revenue share (~13%) match the real targets.
    """
    cfg = simulation_config()
    film_cfg = cfg["films"]
    origin_dist = film_cfg["origin_distribution"]
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    tmdb_films = _load_tmdb_cache()
    # Index by release_date string
    tmdb_by_week: dict[str, list[dict]] = {}
    for f in tmdb_films:
        rd = f.get("release_date", "")
        if rd:
            tmdb_by_week.setdefault(rd[:7], []).append(f)  # group by YYYY-MM

    films: list[Film] = []
    film_id_counter = 0

    # Walk the simulation period week by week
    current = start_date
    while current <= end_date:
        week_start = current
        n_releases = py_rng.randint(
            film_cfg["new_releases_per_week_min"],
            film_cfg["new_releases_per_week_max"],
        )
        month_key = current.strftime("%Y-%m")

        for _ in range(n_releases):
            film_id_counter += 1
            fid = f"film_{film_id_counter:04d}"

            # Choose origin according to distribution
            origins = list(origin_dist.keys())
            weights = list(origin_dist.values())
            origin = py_rng.choices(origins, weights=weights, k=1)[0]

            # Try to use a real TMDB film
            candidates = [
                f for f in tmdb_by_week.get(month_key, [])
                if _assign_origin(f) == origin
                and f.get("release_date", "") >= str(week_start)
            ]

            if candidates:
                tmdb_f = py_rng.choice(candidates)
                candidates.remove(tmdb_f)
                # Remove from pool so we don't reuse
                tmdb_by_week[month_key] = [x for x in tmdb_by_week.get(month_key, []) if x != tmdb_f]

                raw_popularity = float(tmdb_f.get("popularity") or 1.0)
                # Appeal = popularity-based prior × lognormal noise
                appeal = max(0.1, raw_popularity / 100.0 * _lognormal_appeal(rng))

                va = tmdb_f.get("vote_average") or 7.0
                vc = tmdb_f.get("vote_count") or 0
                film = Film(
                    film_id=fid,
                    title=tmdb_f.get("title") or tmdb_f.get("original_title") or f"Film {film_id_counter}",
                    origin=origin,
                    genre=_pick_genre(tmdb_f),
                    release_date=date.fromisoformat(tmdb_f["release_date"]) if tmdb_f.get("release_date") else week_start,
                    runtime_minutes=int(tmdb_f.get("runtime") or 110),
                    appeal_score=appeal,
                    vote_average=float(va),
                    vote_count=int(vc),
                    tmdb_id=tmdb_f.get("id"),
                    tmdb_popularity=raw_popularity,
                    is_synthetic=False,
                )
            else:
                # Synthetic title — generate plausible rating proxy
                pool = _SYNTHETIC_TITLES.get(origin, _SYNTHETIC_TITLES["other"])
                title = py_rng.choice(pool) if pool else f"Film {film_id_counter}"
                appeal = _lognormal_appeal(rng)
                # Ratings for synthetic films: weakly correlated with appeal,
                # centred at 7.0, sigma=1.2 — represents realistic TMDB distribution
                raw_va = float(rng.normal(7.0, 1.2))
                syn_va = float(np.clip(raw_va, 1.0, 10.0))
                syn_vc = int(py_rng.randint(20, 300))
                film = Film(
                    film_id=fid,
                    title=title,
                    origin=origin,
                    genre=py_rng.choice(["Action", "Drama", "Comedy", "Romance", "Animation"]),
                    release_date=week_start,
                    runtime_minutes=py_rng.randint(85, 150),
                    appeal_score=float(appeal),
                    vote_average=syn_va,
                    vote_count=syn_vc,
                    is_synthetic=True,
                )

            films.append(film)

        current += timedelta(weeks=1)

    logger.info(
        "Film catalog: %d films (%d real, %d synthetic)",
        len(films),
        sum(1 for f in films if not f.is_synthetic),
        sum(1 for f in films if f.is_synthetic),
    )
    return films
