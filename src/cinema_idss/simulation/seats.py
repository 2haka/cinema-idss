"""
Seat geometry and zone classification.

For each seat in a hall, compute:
  - 3D position (x, y, z) where x is lateral, y is depth, z is height
  - distance to screen centre (d)
  - horizontal off-axis angle (ha_deg)
  - vertical viewing angle to screen top (va_deg)
  - zone: Prime | Standard | Side | Front
  - is_accessible: bool (accessible seats priced at Standard)

All coordinates in metres; origin at centre of row A, floor level.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from cinema_idss.config import halls_config

Zone = Literal["Prime", "Standard", "Side", "Front"]

ROW_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass(frozen=True)
class SeatGeometry:
    row: str          # e.g. "A"
    number: int       # 1-indexed
    x: float          # lateral (+ = right of centre)
    y: float          # depth from screen face
    z: float          # height above row-A floor
    d: float          # distance to screen centre
    ha_deg: float     # horizontal off-axis angle
    va_deg: float     # vertical viewing angle (to screen top)
    zone: Zone
    is_accessible: bool
    zone_multiplier: float


def _screen_centre(hall_cfg: dict) -> tuple[float, float, float]:
    """Screen centre position: (0, -screen_distance, screen_bottom + height/2)."""
    h = hall_cfg["screen_height_m"]
    bot = hall_cfg["screen_bottom_height_m"]
    return (0.0, -hall_cfg["screen_distance_m"], bot + h / 2)


def _screen_top(hall_cfg: dict) -> tuple[float, float, float]:
    h = hall_cfg["screen_height_m"]
    bot = hall_cfg["screen_bottom_height_m"]
    return (0.0, -hall_cfg["screen_distance_m"], bot + h)


def _zone_for_seat(
    d: float,
    ha_deg: float,
    va_deg: float,
    optimal_d: float,
    t: dict,
) -> Zone:
    if va_deg > t["front_va_deg"]:
        return "Front"
    if ha_deg > t["side_ha_deg"]:
        return "Side"
    lo = t["prime_d_ratio_lo"] * optimal_d
    hi = t["prime_d_ratio_hi"] * optimal_d
    if lo <= d <= hi and ha_deg <= t["prime_ha_deg"]:
        return "Prime"
    return "Standard"


def _zone_multiplier(zone: Zone, hall_type: str, cfg: dict) -> float:
    mults = cfg["seat_zone_multipliers"]
    if hall_type == "imax":
        return mults["imax_hall"][zone]
    if hall_type == "vip":
        return mults["vip_hall"][zone]
    return mults["standard_hall"][zone]


@lru_cache(maxsize=None)
def build_hall_geometry(hall_type: str) -> list[SeatGeometry]:
    """
    Return geometry for every seat in a hall type.

    Seats are arranged with row A at the front. Origin is at centre of row A,
    floor level. The screen face is at y = -screen_distance_m.
    """
    cfg = halls_config()
    hcfg = cfg["hall_types"][hall_type]
    thresholds = cfg["zone_thresholds"]
    eye_h = cfg["eye_height_m"]
    accessible_rows = set(cfg.get("accessible_rows", ["E"]))
    accessible_positions = set(cfg.get("accessible_seat_positions", []))

    rows = hcfg["rows"]
    spr = hcfg["seats_per_row"]
    aisle_after = set(hcfg["aisle_after_seat"])
    seat_w = hcfg["seat_width_m"]
    aisle_w = hcfg["aisle_width_m"]
    row_pitch = hcfg["row_pitch_m"]
    rake = hcfg["rake_m_per_row"]
    screen_dist = hcfg["screen_distance_m"]
    sw = hcfg["screen_width_m"]
    screen_bot = hcfg["screen_bottom_height_m"]
    sh = hcfg["screen_height_m"]

    optimal_d = 2.5 * sw  # THX guideline

    # Build lateral x positions for seats 1..spr
    # Count aisles before each seat
    xs: list[float] = []
    total_width = spr * seat_w + len(aisle_after) * aisle_w
    offset = -total_width / 2 + seat_w / 2  # leftmost seat centre
    cur_x = offset
    for s in range(1, spr + 1):
        xs.append(cur_x)
        cur_x += seat_w
        if s in aisle_after:
            cur_x += aisle_w

    # Screen centre z
    sc_z = screen_bot + sh / 2
    sc_y = -screen_dist
    st_z = screen_bot + sh   # screen top z

    seats: list[SeatGeometry] = []
    for r in range(rows):
        row_letter = ROW_LETTERS[r]
        row_y = r * row_pitch               # depth from row A
        row_z = r * rake                    # height above row A floor
        eye_z = row_z + eye_h

        for s_idx, seat_x in enumerate(xs):
            seat_num = s_idx + 1
            # Vector from eye to screen centre
            dx = seat_x - 0.0
            dy = row_y - (-screen_dist)   # row_y is from A; screen at -screen_dist → dist = row_y + screen_dist
            dz = eye_z - sc_z

            dist = math.sqrt(dx * dx + dy * dy + dz * dz)
            # horizontal off-axis: angle of lateral offset vs depth
            ha_rad = math.atan2(abs(dx), dy) if dy > 0 else 0.0
            # vertical viewing angle: angle to screen top from eye
            dz_top = st_z - eye_z
            dy_screen = row_y + screen_dist
            va_rad = math.atan2(dz_top, dy_screen) if dy_screen > 0 else 0.0

            ha_deg = math.degrees(ha_rad)
            va_deg = math.degrees(va_rad)

            is_accessible = (
                row_letter in accessible_rows and seat_num in accessible_positions
            )

            if is_accessible:
                zone: Zone = "Standard"
            else:
                zone = _zone_for_seat(dist, ha_deg, va_deg, optimal_d, thresholds)

            multiplier = _zone_multiplier(zone, hall_type, cfg)

            seats.append(SeatGeometry(
                row=row_letter,
                number=seat_num,
                x=round(seat_x, 3),
                y=round(row_y + screen_dist, 3),   # distance from screen face
                z=round(row_z, 3),
                d=round(dist, 2),
                ha_deg=round(ha_deg, 1),
                va_deg=round(va_deg, 1),
                zone=zone,
                is_accessible=is_accessible,
                zone_multiplier=multiplier,
            ))
    return seats


def seat_id(row: str, number: int) -> str:
    return f"{row}{number}"


def parse_seat_id(sid: str) -> tuple[str, int]:
    return sid[0], int(sid[1:])
