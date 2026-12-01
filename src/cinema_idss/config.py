"""
Central configuration loader.

Reads YAML files from the config/ directory and exposes typed objects.
All assumptions from the brief live in those YAML files, never here.
"""

from __future__ import annotations

import os
from datetime import date
from functools import cache
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).parent.parent.parent / "config"


def _load_yaml(name: str) -> dict:
    path = CONFIG_DIR / name
    with path.open() as f:
        return yaml.safe_load(f)


@cache
def simulation_config() -> dict:
    return _load_yaml("simulation.yaml")


@cache
def business_rules_config() -> dict:
    return _load_yaml("business_rules.yaml")


@cache
def evaluation_config() -> dict:
    return _load_yaml("evaluation.yaml")


@cache
def calendar_events_config() -> dict:
    return _load_yaml("calendar_events.yaml")


@cache
def demo_config() -> dict:
    return _load_yaml("demo.yaml")


@cache
def halls_config() -> dict:
    return _load_yaml("halls.yaml")


@cache
def models_config() -> dict:
    return _load_yaml("models.yaml")


def models_dir() -> Path:
    """Trained model artifacts live outside the package and are gitignored."""
    return Path(__file__).parent.parent.parent / "models"


def demo_today() -> date:
    import os
    from datetime import date as _date
    override = os.environ.get("CINEMA_DEMO_TODAY", "").strip()
    if override:
        return _date.fromisoformat(override)
    return _date.fromisoformat(demo_config()["demo_today"])


def data_dir() -> Path:
    return Path(__file__).parent.parent.parent / "data"


def reports_dir() -> Path:
    return Path(__file__).parent.parent.parent / "reports"


def is_demo_mode() -> bool:
    return os.environ.get("CINEMA_DEMO_MODE", "0") == "1"
