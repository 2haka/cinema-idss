"""
API smoke tests.

These tests start the app without a real database or model files,
so they test route registration and schema validation only.
"""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client():
    from cinema_idss.api.app import app
    return TestClient(app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "version" in data


def test_about(client):
    r = client.get("/api/about")
    assert r.status_code == 200
    data = r.json()
    assert "tmdb_attribution" in data
    assert "TMDB" in data["tmdb_attribution"]
    assert "simulated_disclaimer" in data


def test_knowledge_rules(client):
    r = client.get("/api/knowledge/rules")
    assert r.status_code == 200
    data = r.json()
    assert "price_bounds" in data
    assert "max_deviation_down" in data
