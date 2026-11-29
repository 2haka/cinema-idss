# Cinema IDSS — Claude Code Conventions

## Project context
ICS 487 (IDSS), KFUPM Term 261, Team 5. Demo Sunday 6 December 2026.
Build an IDSS that recommends and explains showtime-level ticket prices for a Saudi cinema multiplex.

## Code rules
- Python 3.11 syntax (repo runs on 3.12+). `src` layout, package `cinema_idss`.
- Type hints on every public function; Pydantic for data contracts.
- Maximum ~300 lines per module; prefer small focused functions.
- Names explain intent. Docstrings on public functions explain *why*, not what.
- No magic numbers: all constants in YAML config under `config/`.
- No print debugging: use `logging`. No TODOs, no dead code, no emojis in code.
- All random ops take an explicit `seed` parameter. Global default seed = 42.
- Deterministic: seeds everywhere.

## Leakage rule (critical — updated per BRIEF_V2 §12)
`tmdb_popularity` is FOREVER forbidden in the forecaster (proxies hidden `film_appeal`).
`film_appeal`, `lambda_at_ref_price`, `true_elasticity` are FOREVER forbidden.
`vote_average` and `rating_reliable` (boolean: `vote_count >= 100`) are NOW ALLOWED
because the hidden demand model contains an explicit `rating_effect` factor:
  `rating_effect = clip(1 + k * (vote_average − 6.5), 0.80, 1.25)`  (k=0.10, config)
The raw `vote_count` column is NOT a forecaster feature; use only the boolean.
The test `tests/test_no_leakage.py` enforces this and must stay green.

## Ground-truth separation
`data/generated/ground_truth/` is not read by any model or optimizer — only by evaluation scripts.
The gitignore keeps it out of the repo for the full-size run; the sample stays committed.

## Configuration
All assumptions live in `config/` with a short note per value.
Business rules are in `config/business_rules.yaml`, validated on load with Pydantic.

## Testing
Run `make test` before every commit. Tests live in `tests/`.
Key test files:
- `test_no_leakage.py` — ground-truth leakage
- `test_optimizer.py` — all business rules satisfied
- `test_expected_revenue.py` — hand-computed case
- `test_calibration.py` — simulator within tolerance
- `test_api.py` — API smoke tests

## Commit style (conventional commits)
- `feat(sim): ...`      — simulator or data generation
- `feat(model): ...`    — ML models
- `feat(api): ...`      — FastAPI backend
- `feat(web): ...`      — React frontend
- `test(...): ...`      — tests
- `docs: ...`           — documentation
- `chore: ...`          — tooling, config

## Makefile targets
- `make setup`        — install Python and Node deps
- `make data`         — run calibration + simulator + dataset generation
- `make train`        — train demand forecaster and elasticity model
- `make evaluate`     — run evaluation, sensitivity, robustness
- `make figures`      — generate all report figures
- `make test`         — pytest + ruff + mypy
- `make dev`          — start FastAPI + React in dev mode
- `make demo`         — start with demo mode active
- `make check-offline`— verify everything works without network

## UI design (match the proposal slides)
Colors: cream bg `#F5EDD8`, velvet red `#8B1A2C`, marquee gold `#C9A227`, charcoal `#2C2C2C`.
Fonts: bold display (Playfair Display or similar) + clean sans (Inter).
Components: ticket-stub stat cards, seat-map visual, film-strip dividers.
Lively, not dark. Target 1920×1080 projector display.
Persistent badge on every page: "Simulated sales. Film data from TMDB."
