"""History and gallery endpoints for detection history management."""

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse

from services.database_service import (
    get_history,
    get_detection,
    delete_detection,
    clear_history,
    get_gallery,
    search_history,
    UPLOADS_DIR,
)
from services.csrf_protection import require_csrf_token
from services.error_codes import ErrorCode, not_found_error, forbidden_error

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_auth():
    """Get the auth dependency — lazy import to avoid circular deps."""
    from main import verify_api_key
    return verify_api_key


@router.get("/history", tags=["history"], summary="Get detection history")
async def list_history(limit: int = 50, offset: int = 0):
    """Return past detection results, most recent first."""
    records = get_history(limit=limit, offset=offset)
    for record in records:
        if isinstance(record.get("detections_json"), str):
            record["detections"] = json.loads(record["detections_json"])
            del record["detections_json"]
    return {"history": records, "count": len(records)}


@router.get("/history/search/{query}", tags=["history"], summary="Search detection history")
async def search_detection_history(query: str):
    """Search past detections by species name."""
    records = search_history(query)
    for record in records:
        if isinstance(record.get("detections_json"), str):
            record["detections"] = json.loads(record["detections_json"])
            del record["detections_json"]
    return {"results": records, "count": len(records)}


@router.get("/history/{detection_id}", tags=["history"], summary="Get a specific detection")
async def get_detection_detail(detection_id: str):
    """Return a specific detection by ID."""
    record = get_detection(detection_id)
    if not record:
        raise not_found_error("Detection not found")

    if isinstance(record.get("detections_json"), str):
        record["detections"] = json.loads(record["detections_json"])
        del record["detections_json"]
    return record


@router.delete("/history/{detection_id}", tags=["history"], summary="Delete a detection")
async def delete_detection_record(
    detection_id: str,
    request: Request,
    _csrf: bool = Depends(require_csrf_token),
):
    """Delete a detection and its uploaded image. Requires API key if configured and CSRF token."""
    # Auth check for destructive operations (#6)
    await _get_auth()(request.headers.get("x-api-key"))
    
    success = delete_detection(detection_id)
    if not success:
        raise not_found_error("Detection not found")
    return {"deleted": True, "id": detection_id}


@router.delete("/history", tags=["history"], summary="Clear all history")
async def clear_all_history(
    request: Request,
    _csrf: bool = Depends(require_csrf_token),
):
    """Delete all detection history and uploaded images. Requires API key if configured and CSRF token."""
    await _get_auth()(request.headers.get("x-api-key"))
    
    count = clear_history()
    return {"cleared": True, "deleted_count": count}


@router.get("/gallery", tags=["gallery"], summary="Get species gallery")
async def list_gallery(limit: int = 50):
    """Get a gallery of all detected species with their images."""
    return {"gallery": get_gallery(limit=limit)}


@router.get("/uploads/{filename}", tags=["gallery"], summary="Get uploaded image")
async def get_uploaded_image(filename: str, request: Request):
    """Serve an uploaded image file with path traversal protection."""
    # Sanitize filename to prevent path traversal
    safe_name = Path(filename).name
    if safe_name != filename or ".." in filename or "/" in filename or "\\" in filename:
        raise forbidden_error("Invalid filename")

    file_path = UPLOADS_DIR / safe_name
    if not file_path.exists():
        raise not_found_error("Image not found")

    # Verify file is within uploads directory (prevent path traversal)
    try:
        file_path.resolve().relative_to(UPLOADS_DIR.resolve())
    except ValueError:
        raise forbidden_error("Access denied")

    return FileResponse(file_path)
