# Requirements traceability

Where each course requirement and each proposal promise is met. Pages are in the
manager console (`/manager/...`) or customer site (`/customer`).

## Course grading criteria (ICS 487 project, 40 marks)

| Criterion | Marks | Where it is satisfied | Evidence |
|---|---|---|---|
| Decision problem, domain analysis, literature | 9 | Proposal slides 2-7; About page | `docs/reference/proposal_deck.pdf`, `/manager/about` |
| Data and knowledge acquisition | 18 | TMDB film catalogue, Hijri calendar, Film Commission calibration data, simulated bookings | `scripts/fetch_films.py`, `scripts/fetch_calendar.py`, `data/calibration/`, `docs/simulation.md` |
| IDSS architecture and design | (18) | Four components and a feedback loop: data, models, knowledge base, user interface | `docs/models.md`, `src/cinema_idss/` package layout, `/manager/about` |
| Implementation | (18) | FastAPI backend, React console and booking site, 50 automated tests | `make test`, `make demo` |
| Decision support and explainability | 8 | Recommended price per showtime; "why this price" with SHAP drivers, price breakdown, revenue curve, rule trace; approve or override with reason | `/manager/showtime/:id`, `/manager/board`, `/manager/decisions` |
| Implementation and demonstration | (8) | Live demo: customer books at the IDSS price, manager reviews, approves, retrains | `make demo`, `docs/demo_script.md` |
| Evaluation and results | 5 | Five-policy simulation, 20-draw robustness, sensitivity, forecast accuracy, elasticity recovery, feedback-loop gain | `/manager/evaluation`, `docs/evaluation.md`, `reports/results/` |
| Documentation and presentation | (5) | This folder, README, report figures | `docs/`, `make figures` |

## Proposal promises (slides 8-12)

| Proposal | Status | Where |
|---|---|---|
| 01 Collect: movie, box office and calendar data into one dataset | Done | `data/generated/showtimes.parquet` (36,200 showtimes, Jan 2025 - Dec 2026) |
| 02 Forecast demand per showtime and how it responds to price | Done | LightGBM forecaster; censored Poisson elasticity model (`docs/models.md` 1-2) |
| 03 Fine-tune with cross-validation | Done | Optuna, 40 trials, 6-fold expanding-window CV; deviance -30% (`reports/results/tuning_summary.csv`) |
| 04 Optimize profit per showtime under constraints | Done | Grid optimizer with floor, cap, deviation limits and SAR 10 day-to-day limit; 0 limit violations in the demo |
| 05 Explain each recommendation | Done | SHAP drivers, breakdown, revenue curve, rule trace, narrative |
| 06 Learn from feedback | Done | "Retrain with new bookings" on the Evidence page (`docs/models.md` 5) |
| 06 Show measurable gains over current pricing | Done | +9.3% profit, +3.7% revenue vs current practice, 20/20 draws (`docs/evaluation.md`) |
| Evaluation: MAPE and RMSE on held-out data | Done | `reports/results/forecast_metrics.csv` |
| Evaluation: fixed, weekday/weekend tiers, IDSS | Done | P1, P2, P3 in `reports/results/policy_summary.csv` |
| Evaluation: sensitivity to elasticity assumptions | Done | `reports/results/sensitivity_analysis.csv` |
| UI: dashboard with price, occupancy, profit, SHAP, accept or override | Done, as React instead of Streamlit | `/manager` |

## Deliverables (course final-report requirements)

| Deliverable | Status |
|---|---|
| Working prototype with dashboard | `make demo`; run sheet in `docs/demo_script.md` |
| Source code and data files | This repository; generated data and results committed |
| Final report in Word (English and Arabic title) | To be written from `docs/` |
| PowerPoint of the report | To be written |
| Original, editable figures | `make figures` writes SVG, PNG and the CSV behind each figure |
| Similarity report (< 10%) | Team, after the report is written |
