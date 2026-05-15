"""Tests for the health check endpoint."""

import pytest
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


def test_health_returns_ok():
    """Health endpoint should return status ok."""
    response = client.get("/api/healthz")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_health_is_get_only():
    """Health endpoint should not accept POST."""
    response = client.post("/api/healthz")
    assert response.status_code == 405


def test_config_returns_backend():
    """Config endpoint should return the AI backend setting."""
    response = client.get("/api/config")
    assert response.status_code == 200
    data = response.json()
    assert "ai_backend" in data
    assert data["ai_backend"] in ("ollama", "gemini")
