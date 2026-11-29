# CinePrice IDSS

**Intelligent Decision Support System for Dynamic Cinema Ticket Pricing**

ICS 487 (IDSS) · KFUPM Term 261 · Team 5 · Demo Sunday 6 December 2026

> Simulated sales. Film metadata from TMDB. No real transactions.

---

## What it does

CinePrice recommends showtime-level ticket prices for a Saudi cinema multiplex. It combines a LightGBM demand forecaster, a right-censored Poisson elasticity estimator, and a rule-constrained price optimizer to suggest revenue-maximizing prices while respecting business constraints (max deviation from list price, hall floors/caps, opening-night caps).

**Key results (Jan–Jun 2026 test period, seed=42):**

| Policy | Description | Avg Price | Revenue/screen |
|--------|-------------|-----------|----------------|
| P0 | Current practice (fixed list) | SAR 34 | Baseline |
| P3 | IDSS recommended | SAR 44 | +81.7% of P0→P4 gap |
| P4 | Oracle upper bound | SAR 48 | Ceiling |

Demand forecaster WAPE: **35.0%**

---

## Project layout

```
cinema-idss/
├── config/            # YAML config — all constants and business rules
├── data/
│   ├── calibration/   # ~40 films from TMDB (committed)
│   └── generated/     # Simulator output + parquet datasets
├── reports/           # Evaluation CSVs, figures, model metrics
├── scripts/           # CLI helpers (fetch films, seed demo, etc.)
├── src/cinema_idss/   # Python package
│   ├── api/           # FastAPI backend (customer + manager routers)
│   ├── models/        # Demand forecaster + elasticity estimator
│   ├── optimization/  # Price optimizer + rule engine
│   ├── simulation/    # Booking simulator
│   └── storage/       # SQLite DB helpers
├── tests/             # pytest tests
└── web/               # React + Vite + TypeScript frontend
```

---

## How to run

### Prerequisites

- macOS, Linux, or Windows with WSL
- Python 3.11+ and Node.js 18+
- A TMDB API key (optional; the committed film cache is used without it)

### 1. Clone and set up

```bash
git clone https://github.com/2haka/cinema-idss.git
cd cinema-idss
cp .env.example .env   # then put your key in .env as TMDB_API_KEY=... (optional)
make setup             # Python dependencies + npm install in web/
```

### 2. Build the data and train the models (once per machine)

```bash
make data                       # calibration, simulator and film catalogue
make train                      # demand forecaster and elasticity model
python3 scripts/seed_demo.py    # demo bookings and approved prices
```

`models/` and the SQLite database are not committed, so each machine builds them. This takes a few minutes.

### 3. Run the demo (two terminals)

Terminal 1, backend:

```bash
CINEMA_DEMO_MODE=1 python3 -m uvicorn cinema_idss.api.app:app --reload --port 8000
```

Terminal 2, frontend:

```bash
cd web && npx vite --bypass-lock
```

Then open:

- Customer site: http://localhost:5173/customer
- Manager console: http://localhost:5173/manager
- API health check: http://localhost:8000/api/health

To reset the demo bookings and pricing mode, run `python3 scripts/seed_demo.py --reset`, or use the reset action in the manager console.

### 4. Tests

```bash
make test           # ruff, mypy and pytest
make check-offline  # full pipeline with no network and no TMDB key
```

### Troubleshooting

- **"Failed to fetch" in the browser:** the backend is not running on port 8000. Start Terminal 1.
- **Blank manager pages or no prices:** run `make train` and `python3 scripts/seed_demo.py` first.
- **TMDB "Invalid API key":** `.env` must contain `TMDB_API_KEY=` followed by the 32-character key on the same line. The app still runs from the cache without it.

---

## Two-role UI

| Role | URL | Features |
|------|-----|----------|
| Customer | `/customer` | Hero carousel, Now Showing, seat selection (3D view), checkout, booking confirmation, My Bookings |
| Manager | `/manager` | 7-day overview, pricing board (colour-coded by price ratio), per-film analytics, showtime analysis (demand waterfall, SHAP drivers, revenue curve, past comparables), knowledge base (editable rules), decision log, evaluation (P0–P4 comparison), About |

---

## Leakage rules (CLAUDE.md §Leakage rule)

`tmdb_popularity`, `film_appeal`, `lambda_at_ref_price`, `true_elasticity` are **forever forbidden** from the forecaster.  
`vote_average` and `rating_reliable` (boolean: `vote_count >= 100`) are allowed.

---

## Team

- Abdullah Albalwi
- Omar Slik
- Khaled Aljohani
- Omar Altuwayjiri

---

## Disclaimer

> This product uses the TMDB API but is not endorsed or certified by TMDB.  
> All bookings, prices and elasticities are simulated. No real transactions.
