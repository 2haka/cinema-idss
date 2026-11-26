"""
Save real calibration data as CSV files.

Sources: Saudi Film Commission annual report 2025 (via Argaam), weekly releases 2026.
Every number here is from public sources; the "source" column documents it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "src"))

OUT = ROOT / "data" / "calibration"
OUT.mkdir(parents=True, exist_ok=True)


def save_annual_2025() -> None:
    df = pd.DataFrame([
        {"metric": "total_revenue_sar", "value": 920_800_000, "unit": "SAR",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "total_tickets", "value": 18_800_000, "unit": "tickets",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "average_ticket_price", "value": 49, "unit": "SAR",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "n_cinemas", "value": 62, "unit": "cinemas",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "n_screens", "value": 603, "unit": "screens",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "n_films", "value": 538, "unit": "films",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "saudi_films", "value": 11, "unit": "titles",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "saudi_films_revenue_sar", "value": 122_600_000, "unit": "SAR",
         "source": "Saudi Film Commission annual box office report 2025 via Argaam"},
        {"metric": "avg_ticket_price_2024", "value": 48.2, "unit": "SAR",
         "source": "Saudi Film Commission 2024 report"},
        {"metric": "avg_tickets_per_screen_per_day", "value": 85, "unit": "tickets",
         "note": "derived: 18.8M / 603 / 365",
         "source": "Team calculation from Film Commission data"},
    ])
    df.to_csv(OUT / "annual_2025.csv", index=False)
    print(f"Saved {OUT / 'annual_2025.csv'}")


def save_monthly_2025() -> None:
    # Monthly revenue 2025, SAR M (Film Commission via Arab News)
    # Q4 total 176.2 split evenly (assumption)
    df = pd.DataFrame([
        {"month": 1,  "revenue_sar_m": 82.9,  "source": "Saudi Film Commission via Arab News"},
        {"month": 2,  "revenue_sar_m": 38.3,  "source": "Saudi Film Commission via Arab News"},
        {"month": 3,  "revenue_sar_m": 15.0,  "source": "Saudi Film Commission via Arab News", "note": "Ramadan"},
        {"month": 4,  "revenue_sar_m": 94.7,  "source": "Saudi Film Commission via Arab News"},
        {"month": 5,  "revenue_sar_m": 98.7,  "source": "Saudi Film Commission via Arab News"},
        {"month": 6,  "revenue_sar_m": 118.5, "source": "Saudi Film Commission via Arab News"},
        {"month": 7,  "revenue_sar_m": 137.0, "source": "Saudi Film Commission via Arab News"},
        {"month": 8,  "revenue_sar_m": 90.9,  "source": "Saudi Film Commission via Arab News"},
        {"month": 9,  "revenue_sar_m": 68.6,  "source": "Saudi Film Commission via Arab News"},
        {"month": 10, "revenue_sar_m": 58.73, "source": "Team calculation: Q4 total 176.2 split evenly [assumption]"},
        {"month": 11, "revenue_sar_m": 58.73, "source": "Team calculation: Q4 total 176.2 split evenly [assumption]"},
        {"month": 12, "revenue_sar_m": 58.74, "source": "Team calculation: Q4 total 176.2 split evenly [assumption]"},
    ])
    df.to_csv(OUT / "monthly_revenue_2025.csv", index=False)
    print(f"Saved {OUT / 'monthly_revenue_2025.csv'}")


def save_weekly_2026() -> None:
    # Weekly revenue and tickets (Film Commission weekly releases)
    df = pd.DataFrame([
        {"week_start": "2026-04-12", "week_end": "2026-04-18",
         "revenue_sar_m": 19.0, "tickets_k": 376.1,
         "source": "Saudi Film Commission weekly release via Akhbaar24"},
        {"week_start": "2026-04-26", "week_end": "2026-05-02",
         "revenue_sar_m": 26.1, "tickets_k": 475.8,
         "source": "Saudi Film Commission weekly release"},
        {"week_start": "2026-05-03", "week_end": "2026-05-09",
         "revenue_sar_m": 24.4, "tickets_k": 451.3,
         "source": "Saudi Film Commission weekly release"},
        {"week_start": "2026-06-01", "week_end": "2026-06-07",
         "revenue_sar_m": 38.1, "tickets_k": 744.3, "note": "peak week",
         "source": "Saudi Film Commission weekly release via Al Eqtisadiah"},
        {"week_start": "2026-06-15", "week_end": "2026-06-21",
         "revenue_sar_m": 22.4, "tickets_k": 431.7,
         "source": "Saudi Film Commission weekly release"},
        {"week_start": "2026-07-12", "week_end": "2026-07-18",
         "revenue_sar_m": 26.6, "tickets_k": 527.1,
         "source": "Saudi Film Commission weekly release"},
        {"week_start": "2026-09-13", "week_end": "2026-09-19",
         "revenue_sar_m": 16.0, "tickets_k": 329.2, "note": "low week",
         "source": "Saudi Film Commission weekly release"},
    ])
    df.to_csv(OUT / "weekly_2026.csv", index=False)
    print(f"Saved {OUT / 'weekly_2026.csv'}")


def save_list_prices() -> None:
    df = pd.DataFrame([
        {"chain": "Muvi", "hall_type": "standard_day", "price_sar": 34,
         "source": "Muvi website / Film Commission via Argaam, 2024 onward"},
        {"chain": "Muvi", "hall_type": "standard_night", "price_sar": 39,
         "source": "Muvi website / Film Commission via Argaam, 2024 onward"},
        {"chain": "VOX",  "hall_type": "standard",      "price_sar": 35,
         "source": "VOX website (listed as limited-time, Time Out 2024)"},
    ])
    df.to_csv(OUT / "list_prices.csv", index=False)
    print(f"Saved {OUT / 'list_prices.csv'}")


if __name__ == "__main__":
    save_annual_2025()
    save_monthly_2025()
    save_weekly_2026()
    save_list_prices()
    print("All calibration CSVs saved.")
