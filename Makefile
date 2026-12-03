.PHONY: help setup data train evaluate figures seed demo api web reset test lint typecheck check-offline clean

# Everything runs inside a project virtualenv: Homebrew and Debian Pythons refuse
# system-wide pip installs (PEP 668), so `pip install` outside a venv fails.
VENV   := .venv
PYTHON := $(VENV)/bin/python

# ── Environment setup ────────────────────────────────────────────────────────

# First Python 3.11+ on PATH. macOS ships 3.9 as python3, which cannot install the project.
BOOT_PYTHON ?= $(shell for p in python3.14 python3.13 python3.12 python3.11 python3; do \
	command -v $$p >/dev/null 2>&1 && $$p -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null \
	&& echo $$p && break; done)

$(PYTHON):
	@test -n "$(BOOT_PYTHON)" || { echo "ERROR: Python 3.11 or newer not found. macOS: brew install python@3.12"; exit 1; }
	@echo "==> Creating virtualenv in $(VENV) with $(BOOT_PYTHON)"
	$(BOOT_PYTHON) -m venv $(VENV)

setup: $(PYTHON)
	@node -e 'process.exit(Number(process.versions.node.split(".")[0]) < 20 ? 1 : 0)' 2>/dev/null \
		|| { echo "ERROR: Node.js 20 or newer is required (https://nodejs.org or: brew install node)"; exit 1; }
	@echo "==> Installing Python dependencies into $(VENV)"
	$(PYTHON) -m pip install -e ".[dev]"
	@$(PYTHON) -c "import lightgbm" 2>/dev/null \
		|| { echo "ERROR: LightGBM cannot load its OpenMP runtime. macOS: brew install libomp; Linux: apt install libgomp1"; exit 1; }
	@echo "==> Installing Node dependencies"
	cd web && npm install
	@echo "==> Setup complete. Next: make data train, then make demo"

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
	@test -x $(PYTHON) || { echo "ERROR: no .venv yet. Run: make setup"; exit 1; }
	@test -d models/live || { echo "ERROR: no trained models yet (they are not in git). Run: make data train"; exit 1; }
	@echo "==> Seeding demo bookings and approved prices"
	$(PYTHON) scripts/seed_demo.py

reset:
	@echo "==> Restoring live models, business rules and seeded demo state"
	rm -f config/business_rules.local.yaml
	$(PYTHON) scripts/train.py --reset-live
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
	TMDB_API_KEY="" CINEMA_OFFLINE=1 $(PYTHON) -m uvicorn cinema_idss.api.app:app --port 8099 & \
		pid=$$!; sleep 4; curl -s http://localhost:8099/api/health | grep -q '"status":"ok"'; ok=$$?; \
		kill $$pid; exit $$ok
	@echo "==> Offline check passed"

# ── Utilities ────────────────────────────────────────────────────────────────

clean:
	find . -name "__pycache__" -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete 2>/dev/null; true
	rm -f data/calibration/.done data/generated/.done
