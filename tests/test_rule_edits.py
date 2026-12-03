"""Rule edits from the UI apply at once and never rewrite the committed, commented YAML."""

import pytest

from cinema_idss import config
from cinema_idss.knowledge.rules import invalidate_rules_cache, load_rules


@pytest.fixture
def edits_file(tmp_path, monkeypatch):
    path = tmp_path / "business_rules.local.yaml"
    monkeypatch.setattr(config, "RULE_EDITS_FILE", path)
    invalidate_rules_cache()
    return path


def test_edit_applies_without_restart(edits_file):
    default = load_rules().max_day_to_day_change
    config.save_rule_edits({"max_day_to_day_change": default + 5})
    invalidate_rules_cache()
    assert load_rules().max_day_to_day_change == default + 5


def test_nested_edit_keeps_sibling_values(edits_file):
    before = load_rules().price_bounds.standard
    config.save_rule_edits({"price_bounds": {"standard": {"floor": before.floor + 1}}})
    invalidate_rules_cache()
    after = load_rules().price_bounds.standard
    assert after.floor == before.floor + 1
    assert after.cap == before.cap


def test_committed_file_is_untouched(edits_file):
    committed = (config.CONFIG_DIR / "business_rules.yaml").read_text()
    config.save_rule_edits({"max_day_to_day_change": 99})
    assert (config.CONFIG_DIR / "business_rules.yaml").read_text() == committed
    assert "[assumption]" in committed
