"""Wildlife Species Detector — FastAPI Application

Port of the Express 5 API server from artifacts/api-server/src/
Serves both the API endpoints and the frontend static files + templates.
"""

import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends, HTTPException, Security, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import APIKeyHeader
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from config import (
    PORT, LOG_LEVEL, AI_BACKEND, OLLAMA_MODEL, OLLAMA_BASE_URL,
    CORS_ORIGINS, IS_DEV, APP_ENV, RATE_LIMIT_RPM, settings,
)
from services.csrf_protection import generate_csrf_token
from services.error_codes import ErrorCode, error_response
from api.routes.health import router as health_router
from api.routes.species import router as species_router
from api.routes.history import router as history_router
from api.routes.species_db import router as species_db_router
from services.database_service import init_db
from services.rate_limiter import limiter
from services.monitoring import record_request, get_metrics
from services.cache_service import get_cache_stats

# ---------------------------------------------------------------------------
# Logging setup (replaces pino + pino-pretty from the original)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    stream=sys.stdout,
)
logger = logging.getLogger("species-detector")

# ---------------------------------------------------------------------------
# API Key Authentication (#6)
# Optional — only enforced if IBIS_API_KEY is set in environment
# ---------------------------------------------------------------------------
API_KEY = os.getenv("API_KEY")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(key: str = Security(api_key_header)):
    """Verify API key for protected endpoints.

    If API_KEY is not set, all requests are allowed (dev mode).
    If set, the key must match for destructive operations.
    """
    if not API_KEY:
        return True  # No auth configured — dev mode
    if key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid or missing API key")
    return True


# ---------------------------------------------------------------------------
# Lifespan — startup/shutdown events
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: startup and shutdown events."""
    logger.info("Environment: %s", APP_ENV.upper())
    if API_KEY:
        logger.info("[OK] API key authentication enabled for destructive endpoints")
    else:
        logger.info("[WARN] No API_KEY set - destructive endpoints are unprotected")
    if AI_BACKEND == "ollama":
        from services.ollama_service import check_ollama_health
        healthy = await check_ollama_health()
        if healthy:
            logger.info("[OK] Ollama is running and model '%s' is available", OLLAMA_MODEL)
        else:
            logger.warning(
                "[WARN] Ollama health check failed. Make sure Ollama is running "
                "and the model is pulled: ollama pull %s", OLLAMA_MODEL
            )
    yield


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Wildlife Species Detector",
    description=(
        "Detect and classify wildlife species from the Indian subcontinent "
        "via image upload. Supports Mammals, Reptiles, Insects, Birds, "
        "Amphibians, and Arachnids."
    ),
    version="1.1.0",
    lifespan=lifespan,
)

# CORS middleware — restricted in production, open in dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS if CORS_ORIGINS != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# ---------------------------------------------------------------------------
# Request tracing middleware — adds correlation IDs for debugging
# ---------------------------------------------------------------------------
@app.middleware("http")
async def request_tracing_middleware(request: Request, call_next):
    """Add request correlation ID for tracing."""
    import uuid
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    # Store in request state for access in route handlers
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ---------------------------------------------------------------------------
# Monitoring middleware (#7) — tracks request metrics
# ---------------------------------------------------------------------------
@app.middleware("http")
async def monitoring_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start) * 1000
    # Only track API endpoints, not static files
    if request.url.path.startswith("/api"):
        record_request(request.url.path, response.status_code, duration_ms)
    return response


# ---------------------------------------------------------------------------
# Security headers middleware
# ---------------------------------------------------------------------------
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    # Content Security Policy
    if not IS_DEV:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data: blob:; "
            "connect-src 'self';"
        )
    
    # Other security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    if not IS_DEV:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    return response


# ---------------------------------------------------------------------------
# Global exception handler with structured errors
# ---------------------------------------------------------------------------
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle uncaught exceptions with structured error responses."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.error(
        "Unhandled error [request_id=%s, path=%s]: %s",
        request_id, request.url.path, exc, exc_info=True
    )
    
    if IS_DEV:
        details = {"exception": str(exc), "type": type(exc).__name__}
    else:
        details = {"request_id": request_id}
    
    return error_response(
        status_code=500,
        error_code=ErrorCode.INTERNAL_ERROR,
        message="An unexpected error occurred. Please try again.",
        details=details,
    )


# ---------------------------------------------------------------------------
# Static files & templates
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------
app.include_router(health_router, prefix="/api")
app.include_router(species_router, prefix="/api")
app.include_router(history_router, prefix="/api")
app.include_router(species_db_router, prefix="/api")

# Initialize SQLite database
init_db()


# ---------------------------------------------------------------------------
# Frontend route with CSRF token
# ---------------------------------------------------------------------------
@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def serve_frontend(request: Request, response: Response):
    """Serve the Wildlife Species Detector frontend with CSRF token."""
    # Generate and set CSRF token cookie
    csrf_token = generate_csrf_token()
    response = templates.TemplateResponse("index.html", {
        "request": request,
        "ai_backend": AI_BACKEND,
        "csrf_token": csrf_token,
    })
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=True,
        secure=not IS_DEV,
        samesite="strict",
        max_age=3600,
    )
    return response


# ---------------------------------------------------------------------------
# Config endpoint
# ---------------------------------------------------------------------------
@app.get("/api/config", tags=["config"])
async def get_config():
    """Return current AI backend configuration."""
    config = {"ai_backend": AI_BACKEND, "environment": APP_ENV}
    if AI_BACKEND == "ollama":
        config["ollama_model"] = OLLAMA_MODEL
        config["ollama_url"] = OLLAMA_BASE_URL
    else:
        config["note"] = "Using Gemini cloud API"
    config["auth_enabled"] = bool(API_KEY)
    config["rate_limit_rpm"] = RATE_LIMIT_RPM
    return config


# ---------------------------------------------------------------------------
# CSRF token endpoint
# ---------------------------------------------------------------------------
@app.get("/api/csrf-token", tags=["security"])
async def get_csrf_token(response: Response):
    """Get a new CSRF token for state-changing operations."""
    token = generate_csrf_token()
    response.set_cookie(
        key="csrf_token",
        value=token,
        httponly=True,
        secure=not IS_DEV,
        samesite="strict",
        max_age=3600,
    )
    return {"csrf_token": token}


# ---------------------------------------------------------------------------
# Monitoring endpoint (#7)
# ---------------------------------------------------------------------------
@app.get("/api/metrics", tags=["monitoring"])
async def metrics_endpoint():
    """Return request metrics and system health stats."""
    return {
        "requests": get_metrics(),
        "cache": get_cache_stats(),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn

    logger.info("Starting Wildlife Species Detector on port %d", PORT)
    logger.info("AI Backend: %s", AI_BACKEND.upper())
    if AI_BACKEND == "ollama":
        logger.info("Ollama model: %s @ %s", OLLAMA_MODEL, OLLAMA_BASE_URL)
    else:
        logger.info("Using Gemini cloud API (rate limits apply)")

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=PORT,
        reload=IS_DEV,
        log_level=LOG_LEVEL,
    )
