"""Tests for structured error codes."""

import pytest

from services.error_codes import (
    ErrorCode,
    APIError,
    validation_error,
    unauthorized_error,
    forbidden_error,
    not_found_error,
    internal_error,
    service_unavailable_error,
)


def test_error_code_enum():
    """Test ErrorCode enum values."""
    assert ErrorCode.INVALID_FILE_TYPE.value == "INVALID_FILE_TYPE"
    assert ErrorCode.INTERNAL_ERROR.value == "INTERNAL_ERROR"
    assert ErrorCode.NOT_FOUND.value == "NOT_FOUND"


def test_api_error_structure():
    """Test APIError structure."""
    error = APIError(
        status_code=400,
        error_code=ErrorCode.INVALID_PARAMETERS,
        message="Invalid input",
        details={"field": "email"},
    )
    
    assert error.status_code == 400
    assert error.error_code == ErrorCode.INVALID_PARAMETERS
    assert error.message == "Invalid input"
    assert error.details == {"field": "email"}
    
    # Check detail structure
    assert error.detail["error_code"] == "INVALID_PARAMETERS"
    assert error.detail["message"] == "Invalid input"
    assert error.detail["details"]["field"] == "email"


def test_validation_error():
    """Test validation error helper."""
    error = validation_error("Invalid email format")
    
    assert error.status_code == 400
    assert error.error_code == ErrorCode.INVALID_PARAMETERS
    assert error.message == "Invalid email format"


def test_unauthorized_error():
    """Test unauthorized error helper."""
    error = unauthorized_error()
    
    assert error.status_code == 401
    assert error.error_code == ErrorCode.UNAUTHORIZED


def test_forbidden_error():
    """Test forbidden error helper."""
    error = forbidden_error("Access denied")
    
    assert error.status_code == 403
    assert error.error_code == ErrorCode.FORBIDDEN
    assert error.message == "Access denied"


def test_not_found_error():
    """Test not found error helper."""
    error = not_found_error("User not found")
    
    assert error.status_code == 404
    assert error.error_code == ErrorCode.NOT_FOUND
    assert error.message == "User not found"


def test_internal_error():
    """Test internal error helper."""
    error = internal_error("Database connection failed", ErrorCode.DATABASE_ERROR)
    
    assert error.status_code == 500
    assert error.error_code == ErrorCode.DATABASE_ERROR
    assert error.message == "Database connection failed"


def test_service_unavailable_error():
    """Test service unavailable error helper."""
    error = service_unavailable_error("AI service down", ErrorCode.AI_SERVICE_UNAVAILABLE)
    
    assert error.status_code == 503
    assert error.error_code == ErrorCode.AI_SERVICE_UNAVAILABLE
    assert error.message == "AI service down"


def test_error_with_details():
    """Test error with additional details."""
    error = internal_error(
        "Processing failed",
        ErrorCode.INTERNAL_ERROR,
        details={"step": "image_resize", "reason": "invalid_format"},
    )
    
    assert error.details["step"] == "image_resize"
    assert error.details["reason"] == "invalid_format"
