# CinePrice IDSS

**An intelligent decision-support system for dynamic cinema ticket pricing**

ICS 487 · KFUPM · Team 5 · Demo: Sunday 6 December 2026

> Simulated sales. Film metadata from TMDB. No real transactions.

---

## Contents

- [Quick start](#quick-start)
- [What it does](#what-it-does)
- [Using the demo](#using-the-demo)
- [Commands](#commands)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Troubleshooting](#troubleshooting)
- [Team](#team)

---

## Quick start

Requirements: Python 3.11+, Node.js 18+, and macOS, Linux or WSL.

```bash
git clone https://github.com/2haka/cinema-idss.git
cd cinema-idss
cp .env.example .env     # optional: set TMDB_API_KEY in .env
make setup               # Python and Node dependencies
make data train          # build data and models (a few minutes, once per machine)
make demo                # seed demo bookings, then start the API and the web app
```

Then open:

- **Customer site:** http://localhost:5173/customer
- **Manager console:** http://localhost:5173/manager

`make demo` runs both servers in the foreground. Press `Ctrl+C` to stop them.

---

## What it does

CinePrice recommends a price for every showtime at a Saudi multiplex. It answers three questions:

1. **How many tickets will sell?** A LightGBM demand forecaster, compared with seasonal-naive and linear baselines.
2. **How sensitive is demand to price?** A right-censored Poisson estimator, so sold-out shows do not hide demand.
3. **Which price maximises revenue within the rules?** A rule-constrained optimiser that keeps prices within set limits of the list price, respects hall floors and caps, and caps opening-night prices.

Every price comes with an explanation: the price breakdown, SHAP drivers, a revenue curve, and a decision log.

Headline numbers are in [docs/evaluation.md](docs/evaluation.md). Forecast accuracy on the simulated test set is a WAPE of 35.0%, against 63.9% for the seasonal-naive baseline (`reports/results/forecast_metrics.csv`).

---

## Using the demo

| Role | URL | What to try |
|------|-----|-------------|
| Customer | `/customer` | Browse films, pick a showtime, choose seats, read the price breakdown, book (no payment) |
| Manager | `/manager` | Overview and forecast, pricing board, "why this price" analysis, films, evaluation, rules, decision log |

To restore the seeded bookings and pricing mode, run `make reset`.

---

## Commands

| Command | What it does |
|---------|--------------|
| `make setup` | Install Python and Node dependencies |
| `make data` | Build calibration data, simulator output and the film catalogue |
| `make train` | Train the demand forecaster and elasticity model into `models/` |
| `make seed` | Seed demo bookings and approved prices |
| `make demo` | Seed, then run the API and web app together |
| `make api` | Run only the API on port 8000 |
| `make web` | Run only the web app on port 5173 |
| `make reset` | Restore the seeded demo state |
| `make evaluate` | Run policy comparison, sensitivity and robustness checks |
| `make figures` | Regenerate figures in `reports/figures/` |
| `make test` | Lint, type-check and run the pytest suite |
| `make check-offline` | Run the full pipeline with no network and no TMDB key |

Run `make help` for a short list.

---

## Project structure

```
cinema-idss/
├── README.md              # this file
├── Makefile               # every command in one place
├── pyproject.toml         # Python package and tool settings
├── CLAUDE.md, AGENTS.md   # working rules for AI coding agents
├── config/                # constants and business rules (YAML)
├── data/
│   ├── calibration/       # real anchors: box office, list prices, films
│   └── generated/         # simulated showtimes and ground truth
├── docs/                  # documentation (start at docs/README.md)
│   ├── planning/          # build brief and phase plan
│   └── reference/         # course material and background
├── models/                # trained models (generated, not in git)
├── reports/
│   ├── results/           # metric tables (CSV)
│   └── figures/           # charts (SVG and PNG)
├── scripts/               # pipeline steps (data, training, evaluation, demo)
├── src/cinema_idss/       # Python package
│   ├── api/               # FastAPI routes for the customer and manager apps
│   ├── evaluation/        # policy comparison and robustness
│   ├── explain/           # SHAP drivers and plain-language explanations
│   ├── knowledge/         # business rules and their editing
│   ├── models/            # demand forecaster and elasticity estimator
│   ├── optimization/      # price optimiser
│   ├── simulation/        # demand simulator
│   └── storage/           # SQLite bookings and decision log
├── tests/                 # pytest suite
└── web/                   # React + TypeScript customer and manager apps
```

---

## Documentation

- [docs/README.md](docs/README.md): index of all documents
- [docs/simulation.md](docs/simulation.md): how the demand simulator works and what is assumed
- [docs/evaluation.md](docs/evaluation.md): results, confidence intervals and caveats
- [docs/planning/](docs/planning/): build brief and phase status

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| "Failed to fetch" in the browser | The API is not running. Start it with `make api` or `make demo`. |
| Manager pages are empty or show no prices | Run `make train`, then `make seed`. |
| TMDB "Invalid API key" | `.env` must contain `TMDB_API_KEY=` and the 32-character key on the same line. The app still runs from the cache without it. |
| Port 8000 or 5173 already in use | Stop the other process, or change the port in the `api` or `web` target of the Makefile. |

---

## Team

- Abdullah Albalwi
- Omar Slik
- Khaled Aljohani
- Omar Altuwayjiri

---

> This product uses the TMDB API but is not endorsed or certified by TMDB.
> All bookings, prices and elasticities are simulated. No real transactions.
