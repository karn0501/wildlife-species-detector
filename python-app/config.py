"""Application configuration loaded from environment variables.

Supports environment-specific settings via APP_ENV (dev/staging/prod).
Uses Pydantic Settings for validation and type safety.
"""

import logging
import os
from typing import Literal

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()

logger = logging.getLogger("ibis-app")


class Settings(BaseSettings):
    """Application settings with validation."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Environment
    app_env: Literal["dev", "staging", "prod"] = Field(default="dev", description="Application environment")
    
    # AI Backend
    ai_backend: Literal["ollama", "gemini"] = Field(default="ollama", description="AI backend to use")
    
    # Ollama settings
    ollama_base_url: str = Field(default="http://localhost:11434", description="Ollama API base URL")
    ollama_model: str = Field(default="llava", description="Ollama model name")
    
    # Gemini settings
    gemini_api_key: str = Field(default="", description="Gemini API key(s), comma-separated for rotation")
    
    # Server settings
    port: int = Field(default=8080, ge=1, le=65535, description="Server port")
    log_level: Literal["debug", "info", "warning", "error", "critical"] = Field(
        default="info", description="Logging level"
    )
    
    # CORS
    cors_origins: str = Field(default="*", description="Comma-separated CORS origins")
    
    # Rate limiting
    rate_limit_rpm: int = Field(default=30, ge=1, le=1000, description="Rate limit requests per minute")
    
    # Upload limits
    max_upload_size: int = Field(
        default=20 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024, description="Max upload size in bytes"
    )
    
    # Security
    csrf_secret_key: str = Field(default="", description="Secret key for CSRF tokens")
    
    @field_validator("app_env", mode="before")
    @classmethod
    def normalize_env(cls, v: str) -> str:
        return v.lower() if v else "dev"
    
    @field_validator("ai_backend", mode="before")
    @classmethod
    def normalize_backend(cls, v: str) -> str:
        return v.lower() if v else "ollama"
    
    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, v: str) -> str:
        return v.lower() if v else "info"
    
    @field_validator("gemini_api_key")
    @classmethod
    def validate_gemini_key(cls, v: str, info) -> str:
        """Validate Gemini API key if backend is gemini."""
        if info.data.get("ai_backend") == "gemini" and not v:
            raise ValueError(
                "GEMINI_API_KEY is required when AI_BACKEND=gemini. "
                "Get a free key at https://aistudio.google.com/apikey"
            )
        return v
    
    @field_validator("csrf_secret_key")
    @classmethod
    def validate_csrf_key(cls, v: str, info) -> str:
        """Generate CSRF secret if not provided."""
        if not v:
            import secrets
            generated = secrets.token_urlsafe(32)
            logger.warning(
                "[SECURITY] No CSRF_SECRET_KEY set, generated temporary key. "
                "Set CSRF_SECRET_KEY in .env for production!"
            )
            return generated
        return v
    
    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"
    
    @property
    def is_prod(self) -> bool:
        return self.app_env == "prod"
    
    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS origins into a list."""
        if self.cors_origins == "*":
            return ["*"] if self.is_dev else []
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


# Initialize settings with validation
try:
    settings = Settings()
    logger.info("[OK] Configuration validated successfully")
except Exception as e:
    logger.error("[ERROR] Configuration validation failed: %s", e)
    raise


# Backward compatibility exports
APP_ENV = settings.app_env
IS_DEV = settings.is_dev
IS_PROD = settings.is_prod
AI_BACKEND = settings.ai_backend
OLLAMA_BASE_URL = settings.ollama_base_url
OLLAMA_MODEL = settings.ollama_model
PORT = settings.port
LOG_LEVEL = settings.log_level
CORS_ORIGINS = settings.cors_origins_list
RATE_LIMIT_RPM = settings.rate_limit_rpm
MAX_UPLOAD_SIZE = settings.max_upload_size
CSRF_SECRET_KEY = settings.csrf_secret_key


# ---------------------------------------------------------------------------
# Gemini API key rotation
# ---------------------------------------------------------------------------
_gemini_keys: list[str] = []
_gemini_key_index = 0


def get_gemini_api_key() -> str:
    """Get the next Gemini API key using round-robin rotation.

    Supports multiple comma-separated keys in GEMINI_API_KEY for higher rate limits.
    Example: GEMINI_API_KEY=key1,key2,key3  → 45 RPM instead of 15 RPM
    """
    global _gemini_keys, _gemini_key_index

    if not _gemini_keys:
        raw = settings.gemini_api_key
        _gemini_keys = [k.strip() for k in raw.split(",") if k.strip()]
        if not _gemini_keys:
            raise RuntimeError(
                "GEMINI_API_KEY environment variable is required when using Gemini backend. "
                "Get a free key at https://aistudio.google.com/apikey"
            )
        if len(_gemini_keys) > 1:
            logger.info(
                "[OK] %d Gemini API keys loaded — effective rate: %d RPM, %d/day",
                len(_gemini_keys), len(_gemini_keys) * 15, len(_gemini_keys) * 1500,
            )

    key = _gemini_keys[_gemini_key_index % len(_gemini_keys)]
    _gemini_key_index += 1
    return key
