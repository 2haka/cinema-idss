.PHONY: help setup data train evaluate figures seed demo api web reset test lint typecheck check-offline clean

PYTHON := python3
PIP    := pip3
UV     := $(shell command -v uv 2>/dev/null)

# ── Environment setup ────────────────────────────────────────────────────────

setup:
	@echo "==> Installing Python dependencies"
ifdef UV
	uv pip install -e ".[dev]"
else
	$(PIP) install -e ".[dev]"
endif
	@echo "==> Installing Node dependencies"
	cd web && npm install
	@echo "==> Setup complete"

# ── Data pipeline ────────────────────────────────────────────────────────────

data: data/calibration/.done data/generated/.done

data/calibration/.done:
	@echo "==> Saving calibration data"
	$(PYTHON) scripts/save_calibration.py
	@echo "==> Fetching Hijri calendar (falls back to committed config if offline)"
	$(PYTHON) scripts/fetch_calendar.py || echo "Calendar fetch failed; using fallback"
	@echo "==> Fetching TMDB film catalog (falls back to committed cache if offline)"
	$(PYTHON) scripts/fetch_films.py || echo "TMDB fetch failed; using fallback cache"
	touch data/calibration/.done

data/generated/.done: data/calibration/.done
	@echo "==> Generating simulation dataset"
	$(PYTHON) scripts/generate_data.py
	touch data/generated/.done

# ── Model training ───────────────────────────────────────────────────────────

train: data/generated/.done
	@echo "==> Training demand forecaster and baselines"
	$(PYTHON) scripts/train.py

# ── Evaluation ───────────────────────────────────────────────────────────────

evaluate: train
	@echo "==> Running policy evaluation, sensitivity, robustness"
	$(PYTHON) scripts/evaluate.py

# ── Figures ──────────────────────────────────────────────────────────────────

figures: evaluate
	@echo "==> Generating report figures (SVG + PNG + CSV)"
	$(PYTHON) scripts/make_figures.py

# ── Testing ──────────────────────────────────────────────────────────────────

test: lint typecheck
	@echo "==> Running pytest"
	$(PYTHON) -m pytest tests/ -v

lint:
	@echo "==> Ruff lint"
	$(PYTHON) -m ruff check src/ scripts/ tests/

typecheck:
	@echo "==> mypy"
	$(PYTHON) -m mypy src/cinema_idss/ --ignore-missing-imports

# ── Development servers ──────────────────────────────────────────────────────

dev:
	@echo "==> Starting FastAPI (port 8000) + React Vite (port 5173)"
	$(PYTHON) -m uvicorn cinema_idss.api.app:app --reload --port 8000 &
	cd web && npx vite --bypass-lock

seed:
	@echo "==> Seeding demo bookings and approved prices"
	$(PYTHON) scripts/seed_demo.py

reset:
	@echo "==> Restoring seeded demo state"
	$(PYTHON) scripts/seed_demo.py --reset

api:
	CINEMA_DEMO_MODE=1 $(PYTHON) -m uvicorn cinema_idss.api.app:app --reload --port 8000

web:
	cd web && npx vite --bypass-lock

demo: seed
	@echo "==> Starting API (port 8000) and web app (port 5173); Ctrl+C stops both"
	$(MAKE) -j2 api web

help:
	@echo "Setup:      make setup | make data | make train"
	@echo "Run demo:   make demo    (seeds data, then starts API + web)"
	@echo "Pieces:     make api | make web | make seed | make reset"
	@echo "Quality:    make test | make check-offline"
	@echo "Results:    make evaluate | make figures"

# ── Offline check ────────────────────────────────────────────────────────────

check-offline:
	@echo "==> Running offline check (no network, no TMDB key)"
	TMDB_API_KEY="" CINEMA_OFFLINE=1 $(MAKE) data train evaluate
	@echo "==> Starting API (offline smoke test)"
	TMDB_API_KEY="" CINEMA_OFFLINE=1 timeout 10 \
		$(PYTHON) -m uvicorn cinema_idss.api.app:app --port 8099 &
	sleep 3 && curl -s http://localhost:8099/api/health | grep '"status":"ok"'
	@echo "==> Offline check passed"

# ── Utilities ────────────────────────────────────────────────────────────────

clean:
	find . -name "__pycache__" -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete 2>/dev/null; true
	rm -f data/calibration/.done data/generated/.done
