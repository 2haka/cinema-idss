<div align="center">

# CinePrice IDSS

**Intelligent decision support for dynamic cinema ticket pricing**

[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)](src/cinema_idss/api)
[![React](https://img.shields.io/badge/React-Vite-61DAFB?logo=react&logoColor=black)](web)
[![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)](web)
[![LightGBM](https://img.shields.io/badge/LightGBM-forecasting-2E7D32)](src/cinema_idss/models)

ICS 487 · KFUPM · Team 5 · Demo: Sunday 6 December 2026

<sub>Simulated sales · Film metadata from TMDB · No real transactions</sub>

</div>

---

## ⚡ Quick start

**You need:** Python 3.11+, Node.js 20+, `make`, and on macOS `brew install libomp`
(LightGBM's OpenMP runtime; on Linux it is `libgomp1`). On Windows, use WSL.
`make setup` checks all three and says what is missing.

Then, one command at a time:

```bash
git clone https://github.com/2haka/cinema-idss.git
cd cinema-idss
make setup
make data train
make demo
```

- `make setup` (about 30 seconds) creates `.venv` with the first Python 3.11+ it finds and installs everything into it.
- `make data train` (about 2-3 minutes) rebuilds the simulated sales and tunes and trains the models.
  The trained models are not in git, so this step is required once per clone.
- `make demo` seeds the demo bookings and starts both servers. Press `Ctrl+C` to stop them.
- Posters are optional: copy `.env.example` to `.env`, add a `TMDB_API_KEY`, and run
  `.venv/bin/python scripts/fetch_films.py`. Without them the site shows title posters.
- Presenting? `make reset` before you start, then follow [docs/demo_script.md](docs/demo_script.md).

| | URL |
|---|---|
| 🎟️ Customer site | http://localhost:5173/customer |
| 📊 Manager console | http://localhost:5173/manager |

---

## 🧭 What it does

CinePrice sets a price for every showtime at a Saudi multiplex, in three steps:

| Step | Component | Question it answers |
|:---:|---|---|
| 1 | **Demand forecaster** (LightGBM) | How many tickets will sell? |
| 2 | **Elasticity estimator** (right-censored Poisson) | How sensitive is demand to price? |
| 3 | **Rule-constrained optimiser** | Which price maximises revenue within the business rules? |

Every price is explained: a price breakdown, SHAP drivers, a revenue curve and a decision log.
The live models learn from completed showtimes ("Retrain with new bookings" on the Evidence page).

📈 On 4,550 held-out showtimes, the IDSS earns **+9.3% profit** and **+3.7% revenue** over
current practice (list prices plus bank-card offers), in 20 of 20 simulated demand draws, and
matches an oracle that knows the hidden demand. The tuned forecaster's error (WAPE 37%) is well
below both baselines (47% and 65%). Details and limitations: [docs/evaluation.md](docs/evaluation.md);
grading map: [docs/requirements.md](docs/requirements.md).

---

## 🎬 Using the demo

| Role | Try this |
|---|---|
| **Customer** `/customer` | Browse films, pick a showtime, choose seats, read the price breakdown, book (no payment) |
| **Manager** `/manager` | Dashboard, pricing board, "why this price" per showtime, approve or override, evidence and retraining, rules, decision log |

**Presenting?** Follow the 10-minute run sheet in [docs/demo_script.md](docs/demo_script.md).
`make reset` restores the seeded bookings, pricing mode, decision log and first live models.

---

<details>
<summary><b>🛠️ All commands</b></summary>

| Command | What it does |
|---|---|
| `make setup` | Install Python and Node dependencies |
| `make data` | Build calibration data, simulator output and the film catalogue |
| `make train` | Tune (Optuna) and train the forecaster and elasticity model into `models/` |
| `make seed` | Seed demo bookings and approved prices |
| `make demo` | Seed, then run the API and web app together |
| `make api` | Run only the API on port 8000 |
| `make web` | Run only the web app on port 5173 |
| `make reset` | Restore the starting demo state (models, bookings, decisions) |
| `make evaluate` | Policy comparison, sensitivity and robustness |
| `make figures` | Regenerate charts in `reports/figures/` |
| `make test` | Lint, type-check and run the test suite |
| `make check-offline` | Full pipeline with no network and no TMDB key |

Run `make help` for a short list.

</details>

<details>
<summary><b>🗂️ Project structure</b></summary>

```
cinema-idss/
├── Makefile               # every command in one place
├── pyproject.toml         # Python package and tool settings
├── config/                # constants and business rules (YAML)
├── data/
│   ├── calibration/       # real anchors: box office, list prices, films
│   └── generated/         # simulated showtimes and ground truth
├── docs/                  # start at docs/README.md
│   ├── planning/          # build brief and phase plan
│   └── reference/         # course material and background
├── reports/
│   ├── results/           # metric tables (CSV)
│   └── figures/           # charts (SVG and PNG)
├── scripts/               # pipeline steps
├── src/cinema_idss/       # Python package
│   ├── api/               # FastAPI routes (customer and manager)
│   ├── evaluation/        # policy comparison and robustness
│   ├── explain/           # SHAP drivers and explanations
│   ├── knowledge/         # business rules
│   ├── models/            # forecaster and elasticity estimator
│   ├── optimization/      # price optimiser
│   ├── simulation/        # demand simulator
│   └── storage/           # SQLite bookings and decision log
├── tests/                 # pytest suite
└── web/                   # React + TypeScript apps
```

`models/` is generated by `make train` and is not stored in git.

</details>

<details>
<summary><b>🔧 Troubleshooting</b></summary>

| Symptom | Fix |
|---|---|
| "Failed to fetch" in the browser | The API is not running. Start it with `make api` or `make demo`. |
| Manager pages are empty | Run `make train`, then `make seed`. |
| TMDB "Invalid API key" | `.env` must contain `TMDB_API_KEY=` and the key on the same line. The app still runs from the cache without it. |
| Port already in use | Stop the other process, or change the port in the Makefile. |
| `externally-managed-environment` from pip | Use `make setup`; it installs into `.venv`, never into the system Python. |
| `Library not loaded: libomp.dylib` | `brew install libomp` (macOS), then `make setup` again. |
| "Python 3.11 or newer not found" | macOS ships Python 3.9: `brew install python@3.12`, then `make setup`. |
| Business rules behave differently from `config/business_rules.yaml` | Edits from the Business Rules page live in `config/business_rules.local.yaml`; `make reset` removes them. |

</details>

---

## 👥 Team

Abdullah Albalwi · Omar Slik · Khaled Aljohani · Omar Altuwayjiri

---

<sub>This product uses the TMDB API but is not endorsed or certified by TMDB. All bookings, prices and elasticities are simulated.</sub>
