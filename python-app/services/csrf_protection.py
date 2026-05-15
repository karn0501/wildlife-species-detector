"""CSRF protection for state-changing operations.

Implements double-submit cookie pattern for CSRF protection.
"""

import secrets
from typing import Optional

from fastapi import Cookie, Header, HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from config import CSRF_SECRET_KEY, IS_DEV

# Token expires after 1 hour
CSRF_TOKEN_MAX_AGE = 3600

_serializer = URLSafeTimedSerializer(CSRF_SECRET_KEY, salt="csrf-token")


def generate_csrf_token() -> str:
    """Generate a new CSRF token.
    
    Returns:
        Signed CSRF token string
    """
    random_value = secrets.token_urlsafe(32)
    return _serializer.dumps(random_value)


def verify_csrf_token(token: str) -> bool:
    """Verify a CSRF token.
    
    Args:
        token: The CSRF token to verify
    
    Returns:
        True if valid, False otherwise
    """
    try:
        _serializer.loads(token, max_age=CSRF_TOKEN_MAX_AGE)
        return True
    except (BadSignature, SignatureExpired):
        return False


async def require_csrf_token(
    request: Request,
    x_csrf_token: Optional[str] = Header(None, alias="X-CSRF-Token"),
    csrf_token: Optional[str] = Cookie(None),
) -> bool:
    """Dependency to require CSRF token for state-changing operations.
    
    Validates CSRF token from header against cookie value.
    Skipped in dev mode for convenience.
    
    Args:
        request: FastAPI request object
        x_csrf_token: CSRF token from request header
        csrf_token: CSRF token from cookie
    
    Returns:
        True if validation passes
    
    Raises:
        HTTPException: If CSRF validation fails
    """
    # Skip CSRF in dev mode for easier testing
    if IS_DEV:
        return True
    
    # Only check CSRF for state-changing methods
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return True
    
    # Require both header and cookie
    if not x_csrf_token or not csrf_token:
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "CSRF_TOKEN_MISSING",
                "message": "CSRF token missing. Include X-CSRF-Token header and csrf_token cookie.",
            },
        )
    
    # Verify tokens match and are valid
    if x_csrf_token != csrf_token or not verify_csrf_token(csrf_token):
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "CSRF_TOKEN_INVALID",
                "message": "Invalid or expired CSRF token.",
            },
        )
    
    return True
