"""
Enforce ground-truth separation.

TMDB popularity, vote_average, and vote_count must NEVER appear in the
demand forecaster's feature list. This test fails if they are added.
"""

import pytest
from cinema_idss.models.features import FORECASTER_FEATURES, FORBIDDEN_COLUMNS


def test_forbidden_columns_not_in_features():
    """No ground-truth TMDB columns in the forecaster feature list."""
    leaked = set(FORECASTER_FEATURES) & FORBIDDEN_COLUMNS
    assert not leaked, (
        f"Ground-truth leakage detected in FORECASTER_FEATURES: {leaked}. "
        "These columns must stay on the simulator/ground-truth side only."
    )


def test_forbidden_columns_defined():
    """Forbidden column set is non-empty (the guard itself is not vacuous)."""
    assert len(FORBIDDEN_COLUMNS) >= 3
    assert "tmdb_popularity" in FORBIDDEN_COLUMNS
    assert "tmdb_vote_average" in FORBIDDEN_COLUMNS
    assert "tmdb_vote_count" in FORBIDDEN_COLUMNS


def test_ground_truth_imports_not_in_model_modules():
    """
    The models package must not import from simulation.demand (ground truth side).

    We check the import chain at the module level, not runtime execution.
    """
    import importlib
    import ast
    import pathlib

    models_dir = pathlib.Path(__file__).parent.parent / "src" / "cinema_idss" / "models"
    forbidden_import = "cinema_idss.simulation.demand"

    for py_file in models_dir.rglob("*.py"):
        source = py_file.read_text()
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert forbidden_import not in alias.name, (
                        f"{py_file.name} imports from ground-truth module '{alias.name}'"
                    )
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert forbidden_import not in module, (
                    f"{py_file.name} imports from ground-truth module '{module}'"
                )
