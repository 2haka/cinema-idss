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

- Python 3.11+ (tested on 3.12)
- Node.js 18+
- A TMDB API key (optional — calibration data is committed)

```bash
git clone https://github.com/2haka/cinema-idss.git
cd cinema-idss
```

### 1. Install dependencies

```bash
make setup
```

### 2. Generate data and train models

```bash
make data    # run calibration + simulator + dataset generation
make train   # train demand forecaster and elasticity model
```

### 3. Start the demo

```bash
make demo
```

Opens:
- **Customer site**: http://localhost:5173/customer — browse films, pick seats, book tickets
- **Manager console**: http://localhost:5173/manager — pricing board, analysis, IDSS vs fixed mode

### 4. Run tests

```bash
make test    # pytest + ruff + mypy (29 tests)
make check-offline  # verify everything works without network
```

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
