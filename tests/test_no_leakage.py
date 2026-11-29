"""
Enforce ground-truth separation (BRIEF_V2 §12 updated rule).

FOREVER forbidden: tmdb_popularity (proxies film_appeal), and direct ground-truth
columns (film_appeal, lambda_at_ref_price, true_elasticity).

NOW ALLOWED: vote_average and rating_reliable (vote_count >= 100 boolean) because
the hidden demand model now contains an explicit rating_effect factor that makes
the channel observable and non-leaky.
"""

import pytest
from cinema_idss.models.features import FORECASTER_FEATURES, FORBIDDEN_COLUMNS


def test_forbidden_columns_not_in_features():
    """No ground-truth columns in the forecaster feature list."""
    leaked = set(FORECASTER_FEATURES) & FORBIDDEN_COLUMNS
    assert not leaked, (
        f"Ground-truth leakage detected in FORECASTER_FEATURES: {leaked}. "
        "These columns must stay on the simulator/ground-truth side only."
    )


def test_forbidden_columns_defined():
    """Forbidden column set contains the core ground-truth proxies."""
    assert len(FORBIDDEN_COLUMNS) >= 3
    assert "tmdb_popularity" in FORBIDDEN_COLUMNS, "tmdb_popularity must remain forbidden"
    assert "film_appeal" in FORBIDDEN_COLUMNS, "film_appeal (hidden ground truth) must remain forbidden"
    assert "true_elasticity" in FORBIDDEN_COLUMNS, "true_elasticity must remain forbidden"


def test_rating_features_now_allowed():
    """vote_average and rating_reliable must be in FORECASTER_FEATURES (BRIEF_V2 §12)."""
    assert "vote_average" in FORECASTER_FEATURES, (
        "vote_average must be in FORECASTER_FEATURES — it is now allowed because the "
        "hidden demand model contains an explicit rating_effect factor."
    )
    assert "rating_reliable" in FORECASTER_FEATURES, (
        "rating_reliable (vote_count >= 100 boolean) must be in FORECASTER_FEATURES."
    )


def test_popularity_still_forbidden():
    """tmdb_popularity must never be in forecaster features (proxies film_appeal)."""
    assert "tmdb_popularity" not in FORECASTER_FEATURES, (
        "tmdb_popularity is still forbidden — it proxies the hidden film_appeal score."
    )


def test_ground_truth_imports_not_in_model_modules():
    """
    The models package must not import from simulation.demand (ground truth side).

    We check the import chain at the module level, not runtime execution.
    """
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
