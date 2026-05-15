"""Tests for CSRF protection."""

import pytest
from fastapi.testclient import TestClient

from main import app
from services.csrf_protection import generate_csrf_token, verify_csrf_token


client = TestClient(app)


def test_generate_csrf_token():
    """Test CSRF token generation."""
    token1 = generate_csrf_token()
    token2 = generate_csrf_token()
    
    assert token1 != token2
    assert len(token1) > 20
    assert isinstance(token1, str)


def test_verify_valid_token():
    """Test verifying a valid CSRF token."""
    token = generate_csrf_token()
    assert verify_csrf_token(token) is True


def test_verify_invalid_token():
    """Test verifying an invalid CSRF token."""
    assert verify_csrf_token("invalid-token") is False
    assert verify_csrf_token("") is False


def test_csrf_token_endpoint():
    """Test the CSRF token endpoint."""
    response = client.get("/api/csrf-token")
    assert response.status_code == 200
    
    data = response.json()
    assert "csrf_token" in data
    assert len(data["csrf_token"]) > 20
    
    # Check cookie is set
    assert "csrf_token" in response.cookies


def test_delete_without_csrf_in_prod(monkeypatch):
    """Test that DELETE requests require CSRF token in production."""
    # Mock production environment
    monkeypatch.setenv("APP_ENV", "prod")
    
    # Try to delete without CSRF token
    response = client.delete("/api/history/test-id")
    
    # Should fail with 403 in production (or 401 if API key required)
    assert response.status_code in (401, 403)
