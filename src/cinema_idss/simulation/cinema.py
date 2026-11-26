"""
Virtual cinema multiplex configuration.

Reads hall and showtime config from simulation.yaml.
Every constant has a note in the YAML explaining its source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time

from cinema_idss.config import simulation_config


@dataclass(frozen=True)
class Hall:
    hall_id: str
    hall_type: str   # standard | premium | imax | vip
    capacity: int


@dataclass(frozen=True)
class Cinema:
    name: str
    region: str
    halls: tuple[Hall, ...]
    showtimes: tuple[time, ...]

    def halls_by_type(self, hall_type: str) -> list[Hall]:
        return [h for h in self.halls if h.hall_type == hall_type]

    def total_seats(self) -> int:
        return sum(h.capacity for h in self.halls)


def _parse_time(t: str) -> time:
    h, m = t.split(":")
    return time(int(h), int(m))


def build_cinema() -> Cinema:
    """Construct the virtual cinema from config."""
    cfg = simulation_config()
    halls = tuple(
        Hall(
            hall_id=h["id"],
            hall_type=h["type"],
            capacity=h["capacity"],
        )
        for h in cfg["halls"]
    )
    showtimes = tuple(_parse_time(t) for t in cfg["showtimes"])
    return Cinema(
        name=cfg["cinema"]["name"],
        region=cfg["cinema"]["region"],
        halls=halls,
        showtimes=showtimes,
    )


def base_price(hall_type: str, slot: time) -> float:
    """Return the current-practice list price for a hall type and slot."""
    cfg = simulation_config()
    prices = cfg["base_prices"]
    if hall_type == "standard":
        return float(prices["standard_day"] if slot < _parse_time("16:00") else prices["standard_night"])
    return float(prices[hall_type])


def reference_price(hall_type: str) -> float:
    """Return the reference price used in the demand elasticity formula."""
    cfg = simulation_config()
    return float(cfg["reference_prices"][hall_type])
