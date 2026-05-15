"""Structured error codes and responses for the API.

Provides consistent error handling with machine-readable error codes.
"""

from enum import Enum
from typing import Any, Optional

from fastapi import HTTPException
from fastapi.responses import JSONResponse


class ErrorCode(str, Enum):
    """Standard error codes for the API."""
    
    # Validation errors (4xx)
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    NO_FILE_PROVIDED = "NO_FILE_PROVIDED"
    INVALID_MAGIC_BYTES = "INVALID_MAGIC_BYTES"
    INVALID_PARAMETERS = "INVALID_PARAMETERS"
    
    # Authentication/Authorization errors (4xx)
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    INVALID_API_KEY = "INVALID_API_KEY"
    CSRF_TOKEN_MISSING = "CSRF_TOKEN_MISSING"
    CSRF_TOKEN_INVALID = "CSRF_TOKEN_INVALID"
    
    # Resource errors (4xx)
    NOT_FOUND = "NOT_FOUND"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    
    # Rate limiting (4xx)
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    
    # Server errors (5xx)
    INTERNAL_ERROR = "INTERNAL_ERROR"
    AI_BACKEND_ERROR = "AI_BACKEND_ERROR"
    AI_CONNECTION_ERROR = "AI_CONNECTION_ERROR"
    AI_PARSE_ERROR = "AI_PARSE_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    CACHE_ERROR = "CACHE_ERROR"
    
    # Service unavailable (5xx)
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    AI_SERVICE_UNAVAILABLE = "AI_SERVICE_UNAVAILABLE"


class APIError(HTTPException):
    """Custom API error with structured error code."""
    
    def __init__(
        self,
        status_code: int,
        error_code: ErrorCode,
        message: str,
        details: Optional[dict[str, Any]] = None,
    ):
        self.error_code = error_code
        self.message = message
        self.details = details or {}
        
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code.value,
                "message": message,
                "details": self.details,
            },
        )


def error_response(
    status_code: int,
    error_code: ErrorCode,
    message: str,
    details: Optional[dict[str, Any]] = None,
) -> JSONResponse:
    """Create a structured error response.
    
    Args:
        status_code: HTTP status code
        error_code: Machine-readable error code
        message: Human-readable error message
        details: Optional additional error details
    
    Returns:
        JSONResponse with structured error
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "error_code": error_code.value,
            "message": message,
            "details": details or {},
        },
    )


# Convenience functions for common errors
def validation_error(message: str, error_code: ErrorCode = ErrorCode.INVALID_PARAMETERS) -> APIError:
    """Create a validation error (400)."""
    return APIError(400, error_code, message)


def unauthorized_error(message: str = "Authentication required") -> APIError:
    """Create an unauthorized error (401)."""
    return APIError(401, ErrorCode.UNAUTHORIZED, message)


def forbidden_error(message: str = "Access forbidden") -> APIError:
    """Create a forbidden error (403)."""
    return APIError(403, ErrorCode.FORBIDDEN, message)


def not_found_error(message: str = "Resource not found") -> APIError:
    """Create a not found error (404)."""
    return APIError(404, ErrorCode.NOT_FOUND, message)


def rate_limit_error(message: str = "Rate limit exceeded") -> APIError:
    """Create a rate limit error (429)."""
    return APIError(429, ErrorCode.RATE_LIMIT_EXCEEDED, message)


def internal_error(
    message: str = "Internal server error",
    error_code: ErrorCode = ErrorCode.INTERNAL_ERROR,
    details: Optional[dict[str, Any]] = None,
) -> APIError:
    """Create an internal server error (500)."""
    return APIError(500, error_code, message, details)


def service_unavailable_error(
    message: str = "Service temporarily unavailable",
    error_code: ErrorCode = ErrorCode.SERVICE_UNAVAILABLE,
) -> APIError:
    """Create a service unavailable error (503)."""
    return APIError(503, error_code, message)
