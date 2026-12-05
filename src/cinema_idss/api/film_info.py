"""TMDB film details for the manager's pages, from the same catalogue the customer site uses."""

from typing import Any

from cinema_idss.api.routers.customer import _film_by_sim_id, _genres_for_film, _poster_url


def film_card(sim_film_id: str) -> dict[str, Any]:
    """
    Poster, TMDB rating, genres and runtime for a simulator film.

    The manager judges a recommended price partly by the film itself (a well-rated
    blockbuster versus a niche title), so every manager view shows the same poster and
    rating the customer sees. A film missing from the TMDB cache gets empty fields and
    the page falls back to a typographic poster.
    """
    film = _film_by_sim_id(sim_film_id)
    if film is None:
        return {"poster_url": None, "vote_average": 0.0, "vote_count": 0,
                "genres": [], "runtime": None, "release_date": ""}
    return {
        "poster_url": _poster_url(film),
        "vote_average": round(float(film.get("vote_average", 0)), 1),
        "vote_count": int(film.get("vote_count", 0)),
        "genres": _genres_for_film(film),
        "runtime": film.get("runtime"),
        "release_date": film.get("release_date", ""),
    }
