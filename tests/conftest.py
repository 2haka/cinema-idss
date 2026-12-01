"""Shared test setup."""

import pytest

from cinema_idss import config
from cinema_idss.knowledge.rules import invalidate_rules_cache


@pytest.fixture(autouse=True)
def committed_rules_only(tmp_path, monkeypatch):
    """Tests use config/business_rules.yaml, never a developer's local rule edits."""
    monkeypatch.setattr(config, "RULE_EDITS_FILE", tmp_path / "no_rule_edits.yaml")
    invalidate_rules_cache()
    yield
    invalidate_rules_cache()
