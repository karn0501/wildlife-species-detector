"""Tests for configuration validation."""

import os
import pytest
from pydantic import ValidationError

from config import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    """Clean environment variables before each test."""
    # Remove any existing env vars that might interfere
    for key in ["AI_BACKEND", "APP_ENV", "GEMINI_API_KEY", "PORT", "LOG_LEVEL"]:
        monkeypatch.delenv(key, raising=False)


def test_default_settings():
    """Test default settings values."""
    settings = Settings()
    
    assert settings.app_env == "dev"
    assert settings.ai_backend == "ollama"
    assert settings.port == 8080
    assert settings.log_level == "info"
    assert settings.is_dev is True
    assert settings.is_prod is False


def test_environment_normalization():
    """Test that environment values are normalized."""
    settings = Settings(app_env="DEV", ai_backend="OLLAMA", log_level="INFO")
    
    assert settings.app_env == "dev"
    assert settings.ai_backend == "ollama"
    assert settings.log_level == "info"


def test_invalid_port():
    """Test that invalid port raises validation error."""
    with pytest.raises(ValidationError):
        Settings(port=0)
    
    with pytest.raises(ValidationError):
        Settings(port=70000)


def test_invalid_environment():
    """Test that invalid environment raises validation error."""
    with pytest.raises(ValidationError):
        Settings(app_env="invalid")


def test_invalid_backend():
    """Test that invalid AI backend raises validation error."""
    with pytest.raises(ValidationError):
        Settings(ai_backend="invalid")


def test_gemini_requires_api_key():
    """Test that Gemini backend requires API key."""
    with pytest.raises(ValidationError, match="GEMINI_API_KEY is required"):
        Settings(ai_backend="gemini", gemini_api_key="")


def test_cors_origins_parsing():
    """Test CORS origins parsing."""
    settings = Settings(cors_origins="http://localhost:3000,https://example.com")
    
    origins = settings.cors_origins_list
    assert len(origins) == 2
    assert "http://localhost:3000" in origins
    assert "https://example.com" in origins


def test_cors_wildcard_in_dev():
    """Test CORS wildcard in dev mode."""
    settings = Settings(app_env="dev", cors_origins="*")
    
    assert settings.cors_origins_list == ["*"]


def test_cors_restricted_in_prod():
    """Test CORS restricted in production."""
    settings = Settings(app_env="prod", cors_origins="*")
    
    # Wildcard should be ignored in production
    assert settings.cors_origins_list == []


def test_csrf_secret_generation():
    """Test CSRF secret key generation."""
    settings = Settings(csrf_secret_key="")
    
    # Should generate a secret if not provided
    assert len(settings.csrf_secret_key) > 20


def test_upload_size_limits():
    """Test upload size validation."""
    settings = Settings(max_upload_size=10 * 1024 * 1024)
    assert settings.max_upload_size == 10 * 1024 * 1024
    
    with pytest.raises(ValidationError):
        Settings(max_upload_size=500)  # Too small
    
    with pytest.raises(ValidationError):
        Settings(max_upload_size=200 * 1024 * 1024)  # Too large
