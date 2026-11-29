"""
Catalogue integrity tests.

Verifies that every film title in the catalogue is unique, that no title
falls back to the bare "Film N" placeholder, and that synthetic films
carry the is_synthetic flag.
"""

from datetime import date


def test_no_duplicate_titles():
    """Every film in the catalogue has a unique title."""
    from cinema_idss.simulation.films import build_film_catalog

    films = build_film_catalog(date(2025, 1, 1), date(2026, 12, 31), seed=42)
    titles = [f.title for f in films]
    seen: set[str] = set()
    duplicates: list[str] = []
    for t in titles:
        if t in seen:
            duplicates.append(t)
        seen.add(t)
    assert not duplicates, f"Duplicate film titles found: {duplicates[:10]}"


def test_no_film_n_titles():
    """No film title matches the bare 'Film N' placeholder pattern."""
    import re

    from cinema_idss.simulation.films import build_film_catalog

    films = build_film_catalog(date(2025, 1, 1), date(2026, 12, 31), seed=42)
    bad = [f.title for f in films if re.fullmatch(r"Film \d+", f.title)]
    assert not bad, f"Placeholder titles still present: {bad[:10]}"


def test_synthetic_titles_clearly_labelled():
    """Synthetic films have is_synthetic=True and a title starting with 'Synthetic film'."""
    from cinema_idss.simulation.films import build_film_catalog

    films = build_film_catalog(date(2025, 1, 1), date(2026, 12, 31), seed=42)
    for f in films:
        if f.is_synthetic:
            assert f.title.startswith("Synthetic film"), (
                f"Synthetic film {f.film_id} has an unlabelled title: '{f.title}'"
            )


def test_real_films_not_marked_synthetic():
    """Real TMDB films must have is_synthetic=False."""
    from cinema_idss.simulation.films import build_film_catalog

    films = build_film_catalog(date(2025, 1, 1), date(2026, 12, 31), seed=42)
    for f in films:
        if not f.is_synthetic:
            assert not f.title.startswith("Synthetic film"), (
                f"Real film {f.film_id} is mistakenly labelled as synthetic: '{f.title}'"
            )
