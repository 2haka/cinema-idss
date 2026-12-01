"""
Film catalog builder.

Loads the TMDB-cached film data, mapping each film to the simulator catalog
with appeal scores calibrated to match the real concentration targets.
Synthetic films are created only when no real TMDB film is available and are
labelled unambiguously (never shown as "Film N").
"""

from __future__ import annotations

import json
import logging
import random
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from cinema_idss.config import data_dir, simulation_config

logger = logging.getLogger(__name__)

# TMDB columns that may NEVER appear in the demand forecaster features.
# This is enforced by tests/test_no_leakage.py.
FORBIDDEN_FORECASTER_COLUMNS = {"tmdb_popularity", "tmdb_vote_average", "tmdb_vote_count"}

FILM_ORIGINS = ["hollywood", "arab", "saudi", "indian", "other"]

# Month search window (in months) when looking for TMDB films.
_MONTH_SEARCH_RADIUS = 3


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


def _month_window(month_key: str, radius: int) -> list[str]:
    """Return month keys within ±radius months of month_key, centre-out order."""
    year, mo = int(month_key[:4]), int(month_key[5:7])
    result: list[str] = []
    for delta in range(0, radius + 1):
        for sign in ([0] if delta == 0 else [-delta, delta]):
            m = mo + sign
            y = year
            while m <= 0:
                m += 12
                y -= 1
            while m > 12:
                m -= 12
                y += 1
            key = f"{y:04d}-{m:02d}"
            if key not in result:
                result.append(key)
    return result


def _find_tmdb_candidate(
    origin: str,
    month_key: str,
    tmdb_by_month: dict[str, list[dict]],
    py_rng: random.Random,
    used_titles: set[str],
) -> tuple[dict, str] | None:
    """
    Find an unused TMDB film for the requested origin, expanding the search to
    nearby months when necessary. If no same-origin film exists within the window,
    reduces the origin's contribution and picks any available TMDB film. Returns
    (film_dict, actual_origin) or None when the entire TMDB pool is exhausted.
    """
    months = _month_window(month_key, _MONTH_SEARCH_RADIUS)

    # First pass: same origin
    for mk in months:
        candidates = [
            f for f in tmdb_by_month.get(mk, [])
            if _assign_origin(f) == origin
            and (f.get("title") or f.get("original_title") or "") not in used_titles
        ]
        if candidates:
            chosen = py_rng.choice(candidates)
            tmdb_by_month[mk].remove(chosen)
            return chosen, origin

    # No same-origin film found in window — reduce this origin's contribution.
    # Expected for small origins (Saudi, Arab, Indian) in quiet months; summarised once.
    logger.debug(
        "No TMDB %s film found near %s; reducing %s contribution and substituting another origin",
        origin, month_key, origin,
    )

    # Second pass: any origin
    for mk in months:
        candidates = [
            f for f in tmdb_by_month.get(mk, [])
            if (f.get("title") or f.get("original_title") or "") not in used_titles
        ]
        if candidates:
            chosen = py_rng.choice(candidates)
            actual_origin = _assign_origin(chosen)
            tmdb_by_month[mk].remove(chosen)
            return chosen, actual_origin

    return None


def build_film_catalog(
    start_date: date,
    end_date: date,
    seed: int = 42,
) -> list[Film]:
    """
    Build the full film catalog for the simulation period.

    Real TMDB films are used where available, picked without replacement so
    every title is unique. When a requested origin has no available real films,
    the origin contribution is reduced (logged) and a real film from another
    origin is used instead. When the entire TMDB pool is exhausted, a clearly
    labelled synthetic film is created (never "Film N").
    """
    cfg = simulation_config()
    film_cfg = cfg["films"]
    origin_dist = film_cfg["origin_distribution"]
    rng = np.random.default_rng(seed)
    py_rng = random.Random(seed)

    tmdb_films = _load_tmdb_cache()
    # Index by YYYY-MM, keeping list mutable so we can remove picked films
    tmdb_by_month: dict[str, list[dict]] = {}
    for f in tmdb_films:
        rd = f.get("release_date", "")
        if rd:
            tmdb_by_month.setdefault(rd[:7], []).append(f)

    films: list[Film] = []
    film_id_counter = 0
    used_titles: set[str] = set()
    substituted: Counter[str] = Counter()

    current = start_date
    while current <= end_date:
        n_releases = py_rng.randint(
            film_cfg["new_releases_per_week_min"],
            film_cfg["new_releases_per_week_max"],
        )
        month_key = current.strftime("%Y-%m")

        for _ in range(n_releases):
            film_id_counter += 1
            fid = f"film_{film_id_counter:04d}"

            origins = list(origin_dist.keys())
            weights = list(origin_dist.values())
            origin = py_rng.choices(origins, weights=weights, k=1)[0]

            candidate = _find_tmdb_candidate(
                origin, month_key, tmdb_by_month, py_rng, used_titles
            )

            if candidate is not None:
                tmdb_f, actual_origin = candidate
                if actual_origin != origin:
                    substituted[origin] += 1
                raw_popularity = float(tmdb_f.get("popularity") or 1.0)
                appeal = max(0.1, raw_popularity / 100.0 * _lognormal_appeal(rng))
                va = tmdb_f.get("vote_average") or 7.0
                vc = tmdb_f.get("vote_count") or 0
                title = tmdb_f.get("title") or tmdb_f.get("original_title") or ""
                used_titles.add(title)
                film = Film(
                    film_id=fid,
                    title=title,
                    origin=actual_origin,
                    genre=_pick_genre(tmdb_f),
                    release_date=date.fromisoformat(tmdb_f["release_date"])
                    if tmdb_f.get("release_date") else current,
                    runtime_minutes=int(tmdb_f.get("runtime") or 110),
                    appeal_score=appeal,
                    vote_average=float(va),
                    vote_count=int(vc),
                    tmdb_id=tmdb_f.get("id"),
                    tmdb_popularity=raw_popularity,
                    is_synthetic=False,
                )
            else:
                # TMDB pool exhausted — create a clearly labelled synthetic
                genre = py_rng.choice(["Action", "Drama", "Comedy", "Romance", "Animation"])
                title = f"Synthetic film {film_id_counter:03d} ({origin} {genre.lower()})"
                used_titles.add(title)
                appeal = _lognormal_appeal(rng)
                raw_va = float(rng.normal(7.0, 1.2))
                syn_va = float(np.clip(raw_va, 1.0, 10.0))
                syn_vc = int(py_rng.randint(20, 300))
                logger.warning(
                    "TMDB pool exhausted for origin %s in %s; created synthetic: %s",
                    origin, month_key, title,
                )
                film = Film(
                    film_id=fid,
                    title=title,
                    origin=origin,
                    genre=genre,
                    release_date=current,
                    runtime_minutes=py_rng.randint(85, 150),
                    appeal_score=float(appeal),
                    vote_average=syn_va,
                    vote_count=syn_vc,
                    is_synthetic=True,
                )

            films.append(film)

        current += timedelta(weeks=1)

    real_count = sum(1 for f in films if not f.is_synthetic)
    syn_count = sum(1 for f in films if f.is_synthetic)
    logger.info(
        "Film catalog: %d films (%d real TMDB, %d synthetic)",
        len(films), real_count, syn_count,
    )
    if substituted:
        logger.info(
            "Origins with too few TMDB films in some months were topped up from other "
            "origins (expected): %s",
            ", ".join(f"{o} {n}" for o, n in sorted(substituted.items())),
        )
    return films
