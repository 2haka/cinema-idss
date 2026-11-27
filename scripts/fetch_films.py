"""
Fetch and cache TMDB film catalog for the simulation period.

Reads TMDB_API_KEY from .env. Falls back gracefully if offline or key missing.
Downloaded posters are cached under data/calibration/films/posters/.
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
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"
OUT_DIR = ROOT / "data" / "calibration" / "films"
POSTER_DIR = OUT_DIR / "posters"
FILMS_JSON = OUT_DIR / "films.json"

REGION = "SA"
DATE_FROM = "2025-01-01"
DATE_TO = "2026-06-30"
MAX_PAGES = 20   # 400 films is more than enough for the simulation


def get_api_key() -> str | None:
    key = os.environ.get("TMDB_API_KEY", "").strip()
    return key if key and key != "your_key_here" else None


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8))
def _get(client: httpx.Client, url: str, params: dict) -> dict:
    r = client.get(url, params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def fetch_film_pages(client: httpx.Client, api_key: str) -> list[dict]:
    """Fetch paginated /discover/movie results for the SA region in the date range."""
    films: list[dict] = []
    page = 1
    while True:
        data = _get(client, f"{TMDB_BASE}/discover/movie", {
            "api_key": api_key,
            "region": REGION,
            "primary_release_date.gte": DATE_FROM,
            "primary_release_date.lte": DATE_TO,
            "sort_by": "popularity.desc",
            "page": page,
        })
        films.extend(data.get("results", []))
        total_pages = data.get("total_pages", 1)
        logger.info("Page %d / %d (capped at %d), %d films so far", page, total_pages, MAX_PAGES, len(films))
        if page >= min(total_pages, MAX_PAGES):
            break
        page += 1
        time.sleep(0.26)  # stay within TMDB rate limit (4 req/s)
    return films


def enrich_film(client: httpx.Client, api_key: str, film: dict) -> dict:
    """Fetch /movie/{id} for runtime, genres, production_countries."""
    try:
        detail = _get(client, f"{TMDB_BASE}/movie/{film['id']}", {"api_key": api_key})
        film.update({
            "genres": detail.get("genres", []),
            "runtime": detail.get("runtime"),
            "production_countries": detail.get("production_countries", []),
            "original_language": detail.get("original_language", film.get("original_language")),
        })
    except Exception as e:
        logger.warning("Could not enrich film %s: %s", film.get("id"), e)
    return film


def download_poster(client: httpx.Client, poster_path: str, film_id: int) -> None:
    if not poster_path:
        return
    dest = POSTER_DIR / f"tmdb_{film_id}.jpg"
    if dest.exists():
        return
    try:
        r = client.get(f"{TMDB_IMAGE_BASE}{poster_path}", timeout=15)
        r.raise_for_status()
        dest.write_bytes(r.content)
    except Exception as e:
        logger.debug("Poster download failed for %s: %s", film_id, e)


def run() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    POSTER_DIR.mkdir(parents=True, exist_ok=True)

    api_key = get_api_key()
    if not api_key:
        logger.warning("TMDB_API_KEY not set or missing. Using committed cache (if any).")
        if not FILMS_JSON.exists():
            logger.warning("No committed TMDB cache. Simulator will use synthetic titles only.")
        return

    logger.info("Fetching TMDB film catalog for %s to %s, region=%s", DATE_FROM, DATE_TO, REGION)
    with httpx.Client() as client:
        films = fetch_film_pages(client, api_key)
        logger.info("Fetched %d films. Enriching with detail...", len(films))

        enriched: list[dict] = []
        for i, film in enumerate(films):
            enriched.append(enrich_film(client, api_key, film))
            if film.get("poster_path"):
                download_poster(client, film["poster_path"], film["id"])
            if (i + 1) % 20 == 0:
                logger.info("Enriched %d / %d", i + 1, len(films))
            time.sleep(0.26)

    with FILMS_JSON.open("w") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    logger.info("Saved %d films to %s", len(enriched), FILMS_JSON)
    logger.info("Posters: %d downloaded to %s", len(list(POSTER_DIR.glob("*.jpg"))), POSTER_DIR)


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        logger.error("TMDB fetch failed: %s. Build will use committed cache.", e)
        sys.exit(0)   # never fail the build
