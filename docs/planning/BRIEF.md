You are building the final course project for ICS 487 (Intelligent Decision
Support Systems), KFUPM, Term 261, Team 5. It will be demonstrated live to the
instructor on Sunday 6 December 2026 and submitted with a Word report, the code,
and the data files. Build a complete, professional system. Engineering quality
and clear decision support matter more than the number of features.

Before writing code, read this whole brief, then produce a short implementation
plan. Then work through the phases in section 12 without stopping, unless you
are blocked or something in this brief is contradictory.

Reference material is in docs/reference/: the course instructions PDF (project
requirements and grading) and the proposal deck PDF (the visual identity to match:
colors, fonts, ticket-stub cards, marquee style). Read both before planning.

======================================================================
1. THE PROJECT
======================================================================
Title (EN): An Intelligent Decision Support System for Dynamic Cinema Ticket
Pricing and Revenue Optimization
Title (AR): نظام ذكي لدعم القرار في التسعير الديناميكي لتذاكر السينما وتعظيم الإيرادات

Problem: Saudi cinema tickets are expensive and priced almost uniformly
(by hall type and day/night only), regardless of demand. Demand swings strongly
by week, day, time and film, so quiet showtimes run nearly empty while peak
showtimes sell out. Cinemas try to fill seats with bank-card promotions
(50% off, buy-one-get-one), which depend on the customer's card, not on how
full the hall is.

Decision maker: the revenue manager of a cinema multiplex.
Decision: the ticket price for each showtime (film + date + time + hall).
Level of AI involvement: AUGMENT. The system recommends and explains; the
manager approves or overrides. The system never publishes a price by itself.

Contribution: showtime-level, demand-based prices, explained in plain language,
bounded by explicit fairness rules, and the same price for every customer.

======================================================================
2. GRADING (every part of the system must serve these)
======================================================================
- Decision problem, domain analysis, literature: 9
- Building the intelligence (data/knowledge acquisition, IDSS architecture,
  implementation): 18
- Supporting the decision (decision support, explainability, demo): 8
- Validation and communication (evaluation results, documentation): 5
The Word report needs: Design & Implementation/Simulation, Analysis/Discussion of
outcomes, descriptions of algorithms and tools, experiments and results, and
ORIGINAL, EDITABLE figures. Similarity must stay under 10%, so never copy text
from papers or websites into docs.

======================================================================
3. IDSS ARCHITECTURE (make these four components explicit in the code,
   the docs, and the UI)
======================================================================
1. Data management: real calibration data, the booking simulator, generated
   datasets, a SQLite store for decisions and rule changes.
2. Model management: demand forecaster, price-elasticity estimator, price
   optimizer.
3. Knowledge base: business and fairness rules in YAML, validated, editable
   from the UI, every change logged.
4. User interface: a web app for the revenue manager.
Cross-cutting: an explanation layer and a decision log (accountability).

======================================================================
4. DATA AND SIMULATION
======================================================================
No public per-showtime ticket data exists, so we build a simulator calibrated
on real Saudi Film Commission figures. Save these as CSV files in
data/calibration/ with a "source" column.

4.1 Real calibration data
National, 2025 full year (Film Commission annual report, via Argaam):
  revenue SAR 920.8M, 18.8M tickets, average price SAR 49, 62 cinemas,
  603 screens, 538 films. Saudi films: 11 titles (about 3%) earned
  SAR 122.6M (about 13% of revenue). Average price 2024: SAR 48.2.
Monthly revenue 2025, SAR M (Film Commission data via Arab News):
  Jan 82.9, Feb 38.3, Mar 15.0 (Ramadan), Apr 94.7, May 98.7, Jun 118.5,
  Jul 137.0, Aug 90.9, Sep 68.6. Q4 total 176.2 (monthly split not published;
  assume an even split and mark it as an assumption).
Weekly 2026 (Film Commission weekly releases), revenue SAR M / tickets K:
  12-18 Apr 19.0/376.1; 26 Apr-2 May 26.1/475.8; 3-9 May 24.4/451.3;
  week reported 6 Jun 38.1/744.3; 3rd week Jun 22.4/431.7;
  12-18 Jul 26.6/527.1; 13-19 Sep 16.0/329.2.
Concentration: in a typical 2026 week the top 3 films took about 64% of revenue.
Current list prices (2024 onward): standard ticket SAR 34 before 16:00 and
  SAR 39 after, the same on weekdays and weekends.
Derived target: about 85 tickets per screen per day nationally (2025).

4.2 The virtual cinema (fictional multiplex in the Eastern Province;
    do not use real chain names in the data)
Halls (config): 6 Standard x 150 seats, 2 Premium x 120, 1 IMAX x 250,
  1 VIP x 40. Base prices: Standard 34 day / 39 night, Premium 55, IMAX 70,
  VIP 120. All marked as assumptions.
Showtimes: 5 per hall per day (13:00, 16:00, 19:00, 22:00, 00:30).
Period: 1 Jan 2025 to 30 Jun 2026.
Saudi weekend is Friday-Saturday; Thursday night behaves like a weekend night.
Calendar events (config with dates): Ramadan 2025 (1-29 Mar), Eid al-Fitr 2025
  (30 Mar-2 Apr), Eid al-Adha 2025 (6-9 Jun), Ramadan 2026 (18 Feb-19 Mar),
  Eid al-Fitr 2026 (20-23 Mar), Eid al-Adha 2026 (26-29 May), school summer
  holidays. Mark dates as approximate.
Film catalog: see the addendum in section 14 (real films from TMDB, cached).
  3-5 new releases per week with genre, origin (Saudi, Arab, Hollywood, Indian),
  and a hidden appeal score (lognormal). Week-of-run decay. Schedule films to
  halls daily by expected popularity (big films get more and bigger halls).
  Calibrate so the top 3 films take roughly 60-65% of weekly tickets and Saudi
  films roughly 13% of revenue.

4.3 Hidden demand model (ground truth)
  lambda = base x film_appeal x decay^(week_of_run - 1) x day_of_week x slot
           x season x event x hall_factor x exp(noise)
  demand(p) = lambda x (p / reference_price) ^ (-elasticity_segment)
  tickets_sold = min(Poisson(demand(p)), capacity)
Season index follows the 2025 monthly shape. Write a calibration report
(figure + table) comparing the simulated monthly index, weekly swing and
tickets per screen per day against the real targets.

Hidden elasticities by segment (config, clearly labelled as assumptions):
  weekday_day 1.8, weekday_night 1.3, weekend_night 0.9, opening_week 0.7.

4.4 Historical pricing = current practice
The simulated history uses list prices plus bank-card promotions: on each show
a random 10-25% of tickets are sold at 50% off or buy-one-get-one, independent
of demand, plus occasional chain-wide promotion weeks. This reproduces the real
problem and creates the price variation needed to estimate elasticity.

4.5 Ground-truth separation (critical)
Hidden parameters and unconstrained demand go to data/generated/ground_truth/.
Models and the optimizer must never read them; only the evaluation does.
Enforce this with a test.

======================================================================
5. MODELS
======================================================================
5.1 Demand forecaster
LightGBM with a Poisson or Tweedie objective. Target: tickets sold.
Features without leakage: hall type, capacity, day of week, slot, month,
event flags (Ramadan, Eid, school holiday), days since release, week of run,
genre, origin, the film's lagged performance (previous-week tickets per show),
price relative to base price.
Sold-out shows are censored: flag them and document how they are handled.
Time split: train 2025, validate Jan-Mar 2026, test Apr-Jun 2026.
Baselines: seasonal naive (same hall/slot last week) and a linear model.
Metrics: MAE, RMSE, WAPE, and MAPE on shows with at least 10 tickets.
Quantile models (P10, P90) give a confidence band for the UI.

5.2 Price-elasticity estimator
Poisson regression (statsmodels GLM) of tickets on log(price) with segment
interactions and controls (film, week of run, day, slot, hall), excluding
sold-out shows. Report each segment's elasticity with a 95% CI and compare it
with the hidden truth (elasticity recovery).

5.3 Price optimizer
For each showtime, evaluate candidate prices on a SAR 1 grid inside the
knowledge-base bounds. Expected tickets = E[min(Poisson(lambda(p)), capacity)],
computed exactly. Maximize expected revenue; break ties toward the lower price.
Optional concession revenue per attendee (default 0, sensitivity e.g. SAR 15)
as a config assumption. Return the price, the expected tickets/occupancy/revenue,
and which rules were binding.

======================================================================
6. KNOWLEDGE BASE (config/business_rules.yaml, validated with pydantic)
======================================================================
- Price floor and cap per hall type.
- Maximum deviation from base price (e.g. -40% / +25%).
- Maximum day-to-day change for the same film and slot.
- Whole-riyal prices.
- One price for all customers: no personalization, no bank-card dependence.
- An explicit cap for opening nights so sold-out premieres are not surge-priced.
The rule engine returns a trace of which rules changed or bound the price.

======================================================================
7. EXPLAINABILITY
======================================================================
- SHAP (TreeExplainer) per showtime, turned into the top 4 drivers in plain
  English, e.g. "Thursday night +38%", "4th week of run -22%".
- Revenue curve: expected revenue and occupancy against price, marking base,
  recommended, floor and cap.
- Rule trace.
- Template-based narrative (no LLM), e.g. "Recommended SAR 31 instead of 39.
  Expected demand is low (Monday 13:00, 4th week of run). At 39 we expect
  22 tickets (15%); at 31 we expect 34 tickets (23%) and SAR 196 more revenue."
- What-if: change the price, day, slot or hall and recompute live.

======================================================================
8. EVALUATION (scripts that write reports/results/*.csv and figures)
======================================================================
Test period Apr-Jun 2026. All policies face the same random draws
(common random numbers).
  P0 Current practice: list prices + bank promotions
  P1 Single fixed price
  P2 Tiered day/night (34 / 39)
  P3 Our IDSS
  P4 Oracle with true demand and elasticity (upper bound)
Metrics: total revenue, revenue per screen, occupancy, average price paid,
share of shows priced below base, sold-out rate, lost demand, number of price
changes. Report the share of the P0-to-P4 gap that P3 closes.
Breakdowns by segment and hall type.
Sensitivity: elasticity multipliers 0.5, 0.75, 1.0, 1.25, 1.5; deliberately
misspecified elasticity; demand scale; tighter vs looser rules (the
revenue-fairness trade-off).
Robustness: 20 seeds, mean and 95% CI.
Every number in the UI, README and docs must come from these runs. Never
hard-code or invent results. Never tune on the test period. If the IDSS loses
in some segment, report it and explain it.

======================================================================
9. WEB APPLICATION
======================================================================
Stack: FastAPI backend, React + TypeScript + Vite frontend, Tailwind,
Recharts. One command starts both. It must run fully offline.

Design: match our slides. Warm cream background, velvet red, marquee gold,
charcoal text, a bold display font plus a clean sans for body. Ticket-stub stat
cards, a seat-map visual for occupancy, film-strip dividers. Lively, not dark.
Designed for a projector at 1920x1080; check it at that size.

Pages:
1. Overview: KPIs for the selected week against current practice, a price
   heatmap (day x slot), and alerts for shows likely to sell out or run empty.
2. Pricing Planner (main decision screen): pick a date and see every showtime
   (film, hall, time, base price, recommended price, expected tickets and
   occupancy, revenue change, confidence, status). Actions: Approve,
   Override (new price + required reason), Approve all.
3. Showtime Detail: narrative, SHAP drivers, revenue curve, rule trace,
   seat map, what-if controls.
4. Evaluation: policy comparison, sensitivity, segments, forecast accuracy,
   elasticity recovery, calibration fit.
5. Knowledge Base: view and edit rules with validation; changes are logged
   and recommendations recomputed.
6. Decision Log: every approval and override with reason and time.
7. About: the problem, data sources with links, assumptions, and a diagram of
   the four-component architecture.

Demo mode: a fixed demo date in the test period with seeded scenarios: a quiet
weekday afternoon (price drops, occupancy rises), a Thursday-night premiere
(the cap binds), an Eid weekend, and a Saudi film. Add a "Reset demo" button.

======================================================================
10. CODE QUALITY (it must read like a careful human team wrote it)
======================================================================
- Python 3.11, src layout, package cinema_idss, type hints, pydantic.
  Small focused modules (under about 300 lines) and short functions.
- Names that explain intent. Docstrings on public functions that explain why,
  not what. No comment noise, no emojis, no ASCII banners, no "Step 1"
  comments, no TODOs, no dead code, no print debugging (use logging).
- All constants and assumptions live in YAML config with a short note each.
  No magic numbers in code.
- Deterministic: seeds everywhere.
- Tests (pytest): calibration within tolerance, no ground-truth leakage,
  the optimizer respects every rule, the expected-revenue function on a
  hand-computed case, API smoke tests. Frontend passes typecheck and lint.
- Tooling: ruff, mypy, Makefile targets: setup, data, train, evaluate,
  figures, test, dev, demo.
- Git: init the repo and commit per milestone in conventional style
  (feat(sim): ..., test(optimizer): ...). Keep a small sample dataset and the
  final evaluation outputs in the repo, since they are deliverables.
- README: what it is, architecture diagram (Mermaid), quickstart in 3
  commands, how to run the demo, project structure, assumptions and
  limitations, data sources.
- docs/: architecture.md, simulation.md (formulas and calibration),
  models.md (algorithms, features, metrics), evaluation.md (experiment design
  and results), assumptions.md. Write in our own words; these feed the report.
- Report figures: scripts/make_figures.py writes each figure as SVG and
  300-dpi PNG plus the CSV behind it, so charts can be rebuilt natively in Word.
  Keep the architecture diagram source (Mermaid) in docs.
- Create a CLAUDE.md with these conventions so later sessions follow them.

======================================================================
11. REPOSITORY STRUCTURE
======================================================================
cinema-idss/
  README.md  CLAUDE.md  Makefile  pyproject.toml
  config/        simulation.yaml, business_rules.yaml, evaluation.yaml
  data/          calibration/, generated/ (ground_truth/ separate), sample/
  src/cinema_idss/
    simulation/      cinema, films, calendar, demand, generator
    models/          forecasting, elasticity
    optimization/    revenue, optimizer
    knowledge/       rules, rule_engine
    explain/         shap_drivers, narrative
    evaluation/      policies, runner, sensitivity, metrics
    storage/         SQLite decision log and rule history
    api/             FastAPI app, schemas, routers
  scripts/       generate_data, train, evaluate, make_figures
  tests/
  web/           React app
  docs/
  reports/       results/, figures/

======================================================================
12. PHASES (after each: run tests, commit, print a short summary with key
    numbers such as calibration fit or accuracy, then continue)
======================================================================
0. Scaffold, tooling, CLAUDE.md, config files.
1. Calibration data and simulator; calibration report.
2. Dataset generation with ground-truth separation.
3. Demand forecaster and baselines.
4. Elasticity estimator and recovery check.
5. Knowledge base, optimizer, explanations.
6. Evaluation, sensitivity, robustness, figures.
7. FastAPI backend.
8. React frontend.
9. Demo mode, docs, README, final QA from a clean clone.

======================================================================
13. DONE MEANS
======================================================================
- make setup && make data && make train && make evaluate && make dev works
  from a clean clone, offline.
- All tests and linters pass.
- Every page works with real outputs, and the demo scenarios behave as described.
- Evaluation CSVs, figures (SVG + PNG + CSV) and docs exist and agree with the UI.
- A final summary lists the headline results, the assumptions, and the known
  limitations.

======================================================================
14. ADDENDUM: REAL FILM DATA (TMDB) AND OFFLINE-FIRST DESIGN
======================================================================
Replace the fully synthetic film catalog in section 4.2 with a real catalog,
fetched once and cached.

1. Fetch script (scripts/fetch_films.py). Reads TMDB_API_KEY from .env
   (provide .env.example; never commit the key). Uses /discover/movie with
   region=SA over 2025-01-01 to 2026-06-30, paginated, plus /movie/{id} for
   runtime, genres, original_language, release date, and the poster path.
   Download w342 posters. Save everything under data/calibration/films/
   (films.json, posters/). Commit the cache so the repo runs offline and the
   fetch script is optional. Respect rate limits, retry with backoff, log
   failures, and never fail the build when the network or key is missing:
   fall back to the committed cache.

2. Catalog builder. Map each TMDB film to the simulator catalog with release
   week, genre, language/origin (Saudi, Arab, Hollywood, Indian, other),
   runtime. Appeal score = a prior from TMDB popularity rank within its release
   week, times a lognormal noise term, then rescaled so the simulated weekly
   concentration (top 3 films about 60-65% of tickets) and the Saudi share
   (about 13% of revenue) still match the real calibration targets. Titles that
   TMDB lacks (common for Arab and Saudi releases) are filled with clearly
   fictional titles using the same fields. Document the share of real versus
   fictional titles in docs/simulation.md.

3. Leakage rule. TMDB popularity, vote_average and vote_count feed ONLY the
   simulator's appeal prior (ground truth side). The demand forecaster may use
   genre, runtime, origin, week of run and lagged film performance, never
   TMDB popularity or ratings. Add a test that fails if those columns appear in
   the forecaster's feature list.

4. Hijri calendar. scripts/fetch_calendar.py calls the Aladhan Hijri-to-Gregorian
   conversion once to get exact dates for Ramadan, Eid al-Fitr and Eid al-Adha
   for 2025 and 2026, writes config/calendar_events.yaml, and commits it. Fall
   back to the approximate dates in the brief if offline.

5. UI. Show posters and real film titles in the Pricing Planner and Showtime
   Detail, with a persistent, visible badge: "Simulated sales. Film data from
   TMDB." The About page must include the TMDB attribution: "This product uses
   the TMDB API but is not endorsed or certified by TMDB." and a note that
   bookings, prices and elasticities are simulated. Posters load from the local
   cache only.

6. Offline check. Add a make target, check-offline, that runs data, train,
   evaluate and the API with the network disabled or the key removed, and
   passes using the committed caches.
