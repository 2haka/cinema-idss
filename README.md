# Cinema IDSS — Dynamic Ticket Pricing

**ICS 487 (Intelligent Decision Support Systems) · KFUPM Term 261 · Team 5**  
Demo Sunday 6 December 2026

An AUGMENT-level IDSS that recommends and explains showtime-level ticket prices for a virtual Saudi cinema multiplex. A revenue manager reviews, approves, or overrides each recommendation; the system never acts autonomously.

---

## Quick start

```bash
# 1. Install Python and Node dependencies
make setup

# 2. Generate simulated data, train models, run evaluation
make data
make train
make evaluate

# 3. Start full stack (backend + frontend)
make dev
```

Then open http://localhost:5173.

For the demo with a fixed date (2026-04-15) and stable results:

```bash
make demo
```

---

## Makefile targets

| Target | What it does |
|--------|-------------|
| `make setup` | Install Python + Node deps |
| `make data` | Fetch films, run calibration, simulate 18 months of bookings |
| `make train` | Train LightGBM demand forecaster + Poisson GLM elasticity model |
| `make evaluate` | Policy comparison (P0–P4), sensitivity, robustness over 20 seeds |
| `make figures` | Generate all report figures in `reports/figures/` |
| `make test` | pytest + ruff + mypy (must pass before every commit) |
| `make dev` | FastAPI on :8000 + Vite on :5173 |
| `make demo` | Same as dev but fixes date to 2026-04-15 |
| `make check-offline` | Verify everything runs with no network access |

---

## Project layout

```
config/              YAML config (simulation params, business rules, evaluation)
data/
  raw/               TMDB film metadata
  generated/         Simulated booking records; ground_truth/ never read by models
  cinema_idss.db     SQLite: decision log + rule history
docs/reference/      BRIEF.md + reference documents (design spec)
reports/             Evaluation output, figures
scripts/             Data-generation scripts (fetch_films, calibrate, simulate)
src/cinema_idss/
  api/               FastAPI routers + schemas
  explain/           SHAP drivers + template-based narrative
  knowledge/         Business rules (Pydantic) + change log
  models/            LightGBM forecaster, Poisson GLM elasticity, features
  optimization/      Price optimizer (truncated Poisson, SAR 1 grid)
  simulation/        Demand model, cinema layout, calendar utils
tests/               pytest test suite (22 + 5 expected-revenue tests)
web/                 React + TypeScript + Vite + Tailwind CSS v3 frontend
```

---

## Architecture

```
Simulator ──► demand_forecaster (LightGBM Poisson)
                    │
                    ▼
             Price Optimizer ──► Business Rules (Pydantic)
                    │
                    ▼
             SHAP Explainer + Narrative Template
                    │
                    ▼
             FastAPI ──► React UI ──► Manager Decision
                                          │
                                          ▼
                                     SQLite Decision Log
```

### Key design choices

- **Demand model**: LightGBM Poisson regression (500 estimators). Features derived from calendar, hall type, film age, and lagged occupancy. TMDB popularity/votes **never** used as model features (leakage guard enforced by `tests/test_no_leakage.py`).
- **Elasticity**: Bayesian blend — 60% literature prior (day/night/weekend/opening segments) + 40% per-segment Poisson GLM. Bayesian prior prevents sign flips from limited price variation in historical data.
- **Optimizer**: Exact truncated Poisson formula `E[min(X,C)] = Σ P(X>k)` on a SAR 1 price grid. Deterministic — no Monte Carlo.
- **Explanation**: SHAP TreeExplainer + template-based narrative (no LLM dependency).
- **Evaluation**: 5 policies (P0 baseline → P4 Oracle) over Jan–Jun 2026 test period with common random numbers. P3 (IDSS) closes 48% of the P0→P4 revenue gap.

---

## Virtual cinema

| Hall type | Count | Capacity | Base price |
|-----------|-------|----------|------------|
| Standard  | 6     | 150      | SAR 35–37  |
| Premium   | 2     | 120      | SAR 45–55  |
| IMAX      | 1     | 250      | SAR 60–75  |
| VIP       | 1     | 40       | SAR 90–120 |

5 showtimes per day: 13:00, 16:00, 19:00, 22:00, 00:30. Saudi weekend: Fri–Sat.

Simulation period: 2025-01-01 to 2026-06-30 (18 months).

---

## Environment

```bash
# .env (not committed)
TMDB_API_KEY=your_key_here

# Optional
CINEMA_DEMO_MODE=1    # fixes date to 2026-04-15
```

If `TMDB_API_KEY` is absent, `make data` uses the sample film list at `data/raw/films_sample.parquet`.

---

## Tests

```bash
make test
# or directly:
python -m pytest tests/ -v
```

Key test files:

| File | What it checks |
|------|---------------|
| `test_no_leakage.py` | TMDB columns absent from forecaster features |
| `test_optimizer.py` | All 5 business rules satisfied by recommended prices |
| `test_expected_revenue.py` | Truncated Poisson formula matches hand computation |
| `test_calibration.py` | Simulator within 10–600 tickets/screen/day |
| `test_api.py` | FastAPI endpoints respond 200 with correct data |

---

## Disclaimer

> This product uses the TMDB API but is not endorsed or certified by TMDB.
> All bookings, prices and elasticities are simulated. Film metadata from TMDB.
