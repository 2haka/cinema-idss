"""
Film scheduling: assigns films to halls and slots each day.

Big films (high appeal score) get more and bigger halls.
Calibrated so the top 3 films take roughly 60-65% of weekly tickets.
"""

from __future__ import annotations

import random
from datetime import date, timedelta

from cinema_idss.simulation.cinema import Cinema
from cinema_idss.simulation.films import Film


# Halls ranked by prestige: IMAX > Premium > Standard > VIP
_HALL_PRESTIGE = {"imax": 4, "premium": 3, "standard": 2, "vip": 1}


def _active_films(films: list[Film], d: date) -> list[Film]:
    """Films currently in their run window (up to 8 weeks after release)."""
    max_weeks = 8
    return [
        f for f in films
        if f.release_date <= d and (d - f.release_date).days < max_weeks * 7
    ]


def schedule_films(
    films: list[Film],
    cinema: Cinema,
    start: date,
    end: date,
    seed: int = 42,
) -> dict[tuple[date, str, str], Film]:
    """
    Returns a mapping (date, hall_id, slot_str) → Film.

    Strategy:
    - Each day, rank active films by appeal score (descending).
    - Assign the top-appeal film to IMAX first, then Premium halls, then Standard.
    - Each hall shows ONE film per slot (all slots for a hall show the same film that day).
    - VIP hall rotates among top-3 films.
    - If fewer than 10 halls' worth of films are active, repeat top films.
    """
    py_rng = random.Random(seed)
    schedule: dict[tuple[date, str, str], Film] = {}

    halls_by_prestige = sorted(cinema.halls, key=lambda h: _HALL_PRESTIGE.get(h.hall_type, 1), reverse=True)

    current = start
    while current <= end:
        active = _active_films(films, current)
        if not active:
            current += timedelta(days=1)
            continue

        # Sort by appeal score descending
        ranked = sorted(active, key=lambda f: f.appeal_score, reverse=True)

        for hall_idx, hall in enumerate(halls_by_prestige):
            # Film index wraps around if fewer films than halls
            film = ranked[hall_idx % len(ranked)]

            for slot in cinema.showtimes:
                slot_str = slot.strftime("%H:%M")
                schedule[(current, hall.hall_id, slot_str)] = film

        current += timedelta(days=1)

    return schedule
