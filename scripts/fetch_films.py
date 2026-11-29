"""
Fetch and cache TMDB film catalog for the simulation period + demo window.

Reads TMDB_API_KEY from .env. Falls back gracefully if offline or key missing.
Downloaded posters are cached under data/calibration/films/posters/ (w500).
Downloaded backdrops under data/calibration/films/backdrops/ (w1280).
Per-film detail JSON (cast, certification) under data/calibration/films/detail/.
Never fails the build when the network is unavailable.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

load_dotenv(ROOT / ".env")

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

TMDB_BASE = "https://api.themoviedb.org/3"
POSTER_SIZE = "w500"
BACKDROP_SIZE = "w1280"
OUT_DIR = ROOT / "data" / "calibration" / "films"
POSTER_DIR = OUT_DIR / "posters"
BACKDROP_DIR = OUT_DIR / "backdrops"
DETAIL_DIR = OUT_DIR / "detail"
FILMS_JSON = OUT_DIR / "films.json"

REGION = "SA"
# Main catalog: full simulation period
SIM_DATE_FROM = "2025-01-01"
SIM_DATE_TO = "2026-12-31"
MAX_PAGES = 25   # up to 500 films

# Demo window: fetch richer data (backdrops, cast) for recent/upcoming films
DEMO_DATE_FROM = "2026-01-01"   # extended to full 2026
DEMO_DATE_TO = "2026-12-31"

# Quality threshold for downloading backdrops (not just demo window)
BACKDROP_MIN_VOTES = 200
BACKDROP_MIN_RATING = 7.0


def get_api_key() -> str | None:
    key = os.environ.get("TMDB_API_KEY", "").strip()
    return key if key and key != "your_key_here" else None


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
def _get(client: httpx.Client, url: str, params: dict) -> dict:
    r = client.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def _in_demo_window(film: dict) -> bool:
    rd = film.get("release_date", "")
    return bool(rd) and DEMO_DATE_FROM <= rd <= DEMO_DATE_TO


def fetch_film_pages(client: httpx.Client, api_key: str,
                     date_from: str, date_to: str,
                     sort_by: str = "popularity.desc",
                     vote_count_gte: int | None = None,
                     max_pages: int = MAX_PAGES) -> list[dict]:
    """Fetch paginated /discover/movie results for the SA region in the date range."""
    films: list[dict] = []
    page = 1
    params_base: dict = {
        "api_key": api_key,
        "region": REGION,
        "primary_release_date.gte": date_from,
        "primary_release_date.lte": date_to,
        "sort_by": sort_by,
    }
    if vote_count_gte is not None:
        params_base["vote_count.gte"] = vote_count_gte
    while True:
        data = _get(client, f"{TMDB_BASE}/discover/movie", {**params_base, "page": page})
        films.extend(data.get("results", []))
        total_pages = data.get("total_pages", 1)
        logger.info("[%s] Page %d / %d (capped at %d), %d films so far",
                    sort_by, page, total_pages, max_pages, len(films))
        if page >= min(total_pages, max_pages):
            break
        page += 1
        time.sleep(0.26)
    return films


def enrich_film(client: httpx.Client, api_key: str, film: dict,
                fetch_credits: bool = False) -> dict:
    """
    Fetch /movie/{id} for runtime, genres, production_countries, overview.
    If fetch_credits=True also fetch credits (top 5 cast) and certifications.
    """
    film_id = film["id"]
    try:
        detail = _get(client, f"{TMDB_BASE}/movie/{film_id}", {"api_key": api_key})
        film.update({
            "genres": detail.get("genres", []),
            "runtime": detail.get("runtime"),
            "production_countries": detail.get("production_countries", []),
            "original_language": detail.get("original_language", film.get("original_language")),
            "overview": detail.get("overview", film.get("overview", "")),
            "backdrop_path": detail.get("backdrop_path", film.get("backdrop_path")),
            "vote_average": detail.get("vote_average", film.get("vote_average", 0)),
            "vote_count": detail.get("vote_count", film.get("vote_count", 0)),
        })
    except Exception as e:
        logger.warning("Could not enrich film %s: %s", film_id, e)

    if fetch_credits:
        try:
            credits = _get(client, f"{TMDB_BASE}/movie/{film_id}/credits",
                           {"api_key": api_key})
            cast_top5 = [
                {"name": c["name"], "character": c.get("character", "")}
                for c in sorted(credits.get("cast", []),
                                key=lambda x: x.get("order", 999))[:5]
            ]
            film["cast"] = cast_top5
        except Exception as e:
            logger.debug("Credits fetch failed for %s: %s", film_id, e)
            film.setdefault("cast", [])

        try:
            releases = _get(client, f"{TMDB_BASE}/movie/{film_id}/release_dates",
                            {"api_key": api_key})
            cert = ""
            for r in releases.get("results", []):
                if r.get("iso_3166_1") in ("SA", "US"):
                    for rd in r.get("release_dates", []):
                        if rd.get("certification"):
                            cert = rd["certification"]
                            break
                    if cert:
                        break
            film["certification"] = cert
        except Exception as e:
            logger.debug("Release dates fetch failed for %s: %s", film_id, e)
            film.setdefault("certification", "")

        # Save full detail JSON for this film
        DETAIL_DIR.mkdir(parents=True, exist_ok=True)
        with (DETAIL_DIR / f"tmdb_{film_id}.json").open("w") as f:
            json.dump(film, f, ensure_ascii=False)

    return film


def _download_image(client: httpx.Client, path: str, dest: Path, size: str) -> None:
    if not path or dest.exists():
        return
    try:
        url = f"https://image.tmdb.org/t/p/{size}{path}"
        r = client.get(url, timeout=20)
        r.raise_for_status()
        dest.write_bytes(r.content)
    except Exception as e:
        logger.debug("Image download failed %s: %s", path, e)


def run() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    BACKDROP_DIR.mkdir(parents=True, exist_ok=True)

    api_key = get_api_key()
    if not api_key:
        logger.warning("TMDB_API_KEY not set or missing. Using committed cache (if any).")
        if not FILMS_JSON.exists():
            logger.warning("No committed TMDB cache. Simulator will use synthetic titles only.")
        return

    # Load existing cache to avoid re-fetching
    existing: dict[int, dict] = {}
    if FILMS_JSON.exists():
        for f in json.loads(FILMS_JSON.read_text()):
            existing[f["id"]] = f

    logger.info("Fetching TMDB film catalog %s to %s, region=%s",
                SIM_DATE_FROM, SIM_DATE_TO, REGION)
    with httpx.Client() as client:
        # Pass 1: popularity-sorted (broad discovery)
        raw_pop = fetch_film_pages(client, api_key, SIM_DATE_FROM, SIM_DATE_TO,
                                   sort_by="popularity.desc")

        # Pass 2: top-rated 2026 films (vote_count >= 100)
        logger.info("Fetching top-rated 2026 films…")
        raw_rated = fetch_film_pages(client, api_key, "2026-01-01", "2026-12-31",
                                     sort_by="vote_average.desc",
                                     vote_count_gte=100, max_pages=10)

        # Merge deduplicated
        raw_all: list[dict] = []
        seen_merge: set[int] = set()
        for film in raw_pop + raw_rated:
            if film["id"] not in seen_merge:
                seen_merge.add(film["id"])
                raw_all.append(film)
        logger.info("Total unique films after merge: %d. Enriching...", len(raw_all))

        seen: set[int] = set()
        enriched: list[dict] = []

        for i, film in enumerate(raw_all):
            fid = film["id"]
            if fid in seen:
                continue
            seen.add(fid)

            is_demo = _in_demo_window(film)
            is_quality = (
                float(film.get("vote_average", 0)) >= BACKDROP_MIN_RATING
                and int(film.get("vote_count", 0)) >= BACKDROP_MIN_VOTES
            )
            cached = existing.get(fid, {})

            # Re-enrich demo-window and quality films; use cache for the rest
            if not cached or is_demo or is_quality:
                film = {**cached, **film}
                film = enrich_film(client, api_key, film, fetch_credits=(is_demo or is_quality))
                time.sleep(0.3 if (is_demo or is_quality) else 0.26)
            else:
                film = cached

            # Poster (w500) for all
            if film.get("poster_path"):
                _download_image(client,
                                film["poster_path"],
                                POSTER_DIR / f"tmdb_{fid}.jpg",
                                POSTER_SIZE)

            # Backdrop (w1280) for demo-window OR quality-rated films
            if (is_demo or is_quality) and film.get("backdrop_path"):
                _download_image(client,
                                film["backdrop_path"],
                                BACKDROP_DIR / f"tmdb_{fid}.jpg",
                                BACKDROP_SIZE)

            enriched.append(film)
            if (i + 1) % 20 == 0:
                logger.info("Processed %d / %d", i + 1, len(raw_all))

    # Merge with any existing films not in the new query
    merged_ids = {f["id"] for f in enriched}
    for fid, f in existing.items():
        if fid not in merged_ids:
            enriched.append(f)

    with FILMS_JSON.open("w") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    logger.info("Saved %d films to %s", len(enriched), FILMS_JSON)
    posters = len(list(POSTER_DIR.glob("*.jpg")))
    backdrops = len(list(BACKDROP_DIR.glob("*.jpg")))
    logger.info("Posters: %d  Backdrops: %d", posters, backdrops)


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        logger.error("TMDB fetch failed: %s. Build will use committed cache.", e)
        sys.exit(0)   # never fail the build
