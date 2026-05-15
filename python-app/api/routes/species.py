"""Species detection endpoint — port of artifacts/api-server/src/routes/species/index.ts

Accepts multipart/form-data image upload, sends to the configured AI backend
(Ollama local or Gemini cloud), and returns structured species detection results.
"""

import io
import json
import logging
import time

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse

from api.models.species import DetectedSpecies, ErrorResponse, SpeciesDetectionResult
from config import AI_BACKEND, MAX_UPLOAD_SIZE, RATE_LIMIT_RPM
from services.rate_limiter import limiter
from services.error_codes import (
    ErrorCode, validation_error, internal_error, service_unavailable_error, not_found_error
)

logger = logging.getLogger(__name__)

router = APIRouter()

# Allowed MIME types — same as original multer fileFilter
ALLOWED_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}

# Max dimension for AI processing — larger images are resized down
MAX_IMAGE_DIMENSION = 1024

# Magic bytes for image file type verification (#18)
IMAGE_MAGIC_BYTES = {
    b"\xff\xd8\xff": "image/jpeg",           # JPEG
    b"\x89PNG\r\n\x1a\n": "image/png",       # PNG
    b"RIFF": "image/webp",                    # WebP (starts with RIFF...WEBP)
}


def _verify_magic_bytes(image_bytes: bytes, claimed_mime: str) -> bool:
    """Verify that the file's magic bytes match the claimed MIME type.

    Returns True if the file appears to be a genuine image.
    """
    if len(image_bytes) < 12:
        return False

    # Check JPEG
    if image_bytes[:3] == b"\xff\xd8\xff":
        return claimed_mime in ("image/jpeg", "image/jpg")

    # Check PNG
    if image_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return claimed_mime == "image/png"

    # Check WebP (RIFF....WEBP)
    if image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return claimed_mime == "image/webp"

    return False


def _resize_image(image_bytes: bytes, mime_type: str, max_dim: int = MAX_IMAGE_DIMENSION) -> tuple[bytes, str]:
    """Resize image if larger than max_dim to speed up AI inference.

    Also handles EXIF orientation so phone photos display correctly (#8).

    Returns:
        Tuple of (resized_bytes, mime_type). If Pillow is not installed
        or image is already small, returns the original unchanged.
    """
    try:
        from PIL import Image, ImageOps

        img = Image.open(io.BytesIO(image_bytes))

        # Auto-orient based on EXIF data (#8)
        # Phone photos often have rotation metadata that needs to be applied
        try:
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass  # Some images don't have EXIF data

        w, h = img.size

        if w <= max_dim and h <= max_dim:
            # Still re-encode if we rotated via EXIF
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=85, optimize=True)
            return buf.getvalue(), "image/jpeg"

        # Calculate new size preserving aspect ratio
        ratio = min(max_dim / w, max_dim / h)
        new_w, new_h = int(w * ratio), int(h * ratio)

        img = img.resize((new_w, new_h), Image.LANCZOS)

        # Convert to JPEG for consistency and smaller size
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=85, optimize=True)
        resized = buf.getvalue()

        logger.info("Resized image %dx%d -> %dx%d (%.1f KB -> %.1f KB)",
                     w, h, new_w, new_h, len(image_bytes)/1024, len(resized)/1024)
        return resized, "image/jpeg"

    except ImportError:
        logger.debug("Pillow not installed, skipping image resize")
        return image_bytes, mime_type
    except Exception as e:
        logger.warning("Image resize failed, using original: %s", e)
        return image_bytes, mime_type


def _post_process_detections(parsed: dict) -> dict:
    """Post-process AI detections to filter out hallucinations.

    Removes:
    - Human detections with confidence < 0.85 (almost always false positives)
    - Any detection with confidence < 0.2 (garbage/hallucinated)
    - Duplicate detections of the same species
    """
    raw = parsed.get("detections", [])
    filtered = []
    seen_species = set()

    for det in raw:
        confidence = det.get("confidence", 0)
        taxon = (det.get("taxonomicGroup") or "").strip()
        common_name = (det.get("commonName") or "").strip().lower()
        scientific_name = (det.get("scientificName") or "").strip().lower()

        # Filter out very low confidence detections (hallucinations)
        if confidence < 0.2:
            logger.info("Filtered out low-confidence detection: %s (%.0f%%)", common_name, confidence * 100)
            continue

        # Filter out false human detections — only keep if very high confidence
        if taxon == "Human" or common_name == "human" or scientific_name == "homo sapiens":
            if confidence < 0.85:
                logger.info("Filtered out likely false human detection (confidence=%.0f%%)", confidence * 100)
                continue

        # Deduplicate by species name
        species_key = f"{common_name}|{scientific_name}"
        if species_key in seen_species:
            continue
        seen_species.add(species_key)

        filtered.append(det)

    parsed["detections"] = filtered
    return parsed


async def _analyze(image_bytes: bytes, mime_type: str) -> dict:
    """Route to the configured AI backend."""
    if AI_BACKEND == "gemini":
        from services.gemini_service import analyze_image_gemini
        return await analyze_image_gemini(image_bytes, mime_type)
    else:
        from services.ollama_service import analyze_image_ollama
        return await analyze_image_ollama(image_bytes, mime_type)


@router.post(
    "/species/detect",
    response_model=SpeciesDetectionResult,
    responses={
        400: {"model": ErrorResponse, "description": "Bad request"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
    tags=["species"],
    summary="Detect and classify species in an image",
    description=(
        "Analyzes an uploaded image and returns detected species from the IBIS portal "
        "taxonomic groups (Mammals, Reptiles, Insects, Birds, Amphibians, Arachnids) "
        "for the Indian subcontinent"
    ),
)
@limiter.limit(f"{RATE_LIMIT_RPM}/minute")
async def detect_species(request: Request, image: UploadFile = File(..., description="Image file (JPEG, JPG, PNG, WebP) up to 20MB")):
    """Detect and classify wildlife species in an uploaded image."""
    start_time = time.time()

    # --- File validation (port of multer fileFilter + limits) ---
    if not image.filename:
        raise validation_error("No image file provided", ErrorCode.NO_FILE_PROVIDED)

    # Check MIME type
    content_type = image.content_type or ""
    if content_type not in ALLOWED_MIME_TYPES:
        raise validation_error(
            "Only JPEG, JPG, PNG, and WebP images are allowed",
            ErrorCode.INVALID_FILE_TYPE,
        )

    # Read file bytes
    image_bytes = await image.read()

    # Check file size (#19 — reduced to 20 MB)
    if len(image_bytes) > MAX_UPLOAD_SIZE:
        raise validation_error(
            f"File too large. Maximum size is {MAX_UPLOAD_SIZE // (1024 * 1024)}MB.",
            ErrorCode.FILE_TOO_LARGE,
        )

    if len(image_bytes) == 0:
        raise validation_error("No image file provided", ErrorCode.NO_FILE_PROVIDED)

    # Verify magic bytes match claimed MIME type (#18)
    if not _verify_magic_bytes(image_bytes, content_type):
        raise validation_error(
            "File content does not match the declared image type. Please upload a genuine image.",
            ErrorCode.INVALID_MAGIC_BYTES,
        )

    # --- Check response cache ---
    from services.cache_service import get_image_hash, get_cached_response, set_cached_response
    from services.monitoring import record_detection
    image_hash = get_image_hash(image_bytes)
    cached = get_cached_response(image_hash)
    if cached:
        processing_time = (time.time() - start_time) * 1000
        logger.info("Cache hit for image hash %s (%.0fms)", image_hash[:8], processing_time)
        raw_detections = cached.get("detections", [])
        detections = []
        for det in raw_detections:
            try:
                detections.append(DetectedSpecies(**det))
            except Exception:
                pass
        record_detection(len(detections))
        return SpeciesDetectionResult(
            detections=detections,
            totalDetected=len(detections),
            imageAnalysisSummary=cached.get("imageAnalysisSummary", "Analysis complete (cached)"),
            processingTime=processing_time,
        )

    # --- Resize large images for faster AI processing ---
    image_bytes_for_ai, ai_content_type = _resize_image(image_bytes, content_type)

    logger.info(
        "Processing image for species detection (backend=%s, size=%d, mime=%s)",
        AI_BACKEND, len(image_bytes_for_ai), ai_content_type,
    )

    # --- AI Analysis ---
    try:
        parsed = await _analyze(image_bytes_for_ai, ai_content_type)
    except ConnectionError as e:
        logger.error("AI backend connection failed: %s", e)
        raise service_unavailable_error(str(e), ErrorCode.AI_CONNECTION_ERROR)
    except ValueError as e:
        logger.error("Failed to parse AI response: %s", e)
        raise internal_error(
            "Failed to parse species detection results. Please try again.",
            ErrorCode.AI_PARSE_ERROR,
        )
    except Exception as e:
        logger.error("Species detection failed: %s", e, exc_info=True)
        raise internal_error(
            "Image analysis failed. Please try again.",
            ErrorCode.AI_BACKEND_ERROR,
        )

    # --- Post-process to filter false detections ---
    parsed = _post_process_detections(parsed)

    # --- Cache the response ---
    set_cached_response(image_hash, parsed)

    # --- Build response ---
    processing_time = (time.time() - start_time) * 1000  # Convert to milliseconds

    raw_detections = parsed.get("detections", [])

    # Validate each detection through the Pydantic model
    detections = []
    for det in raw_detections:
        try:
            detections.append(DetectedSpecies(**det))
        except Exception as e:
            logger.warning("Skipping malformed detection: %s — %s", det, e)

    summary = parsed.get("imageAnalysisSummary", "Analysis complete")

    logger.info("Species detection completed (detections=%d, time=%.0fms)", len(detections), processing_time)
    record_detection(len(detections))

    # --- Save to history ---
    try:
        from services.database_service import save_detection
        save_detection(
            image_bytes=image_bytes,
            original_filename=image.filename or "upload.jpg",
            detections=raw_detections,
            summary=summary,
            total_detected=len(detections),
            processing_time=processing_time,
        )
    except Exception as e:
        logger.warning("Failed to save to history: %s", e)

    return SpeciesDetectionResult(
        detections=detections,
        totalDetected=len(detections),
        imageAnalysisSummary=summary,
        processingTime=processing_time,
    )


# ---------------------------------------------------------------------------
# Export endpoint — download results as JSON or CSV (#5)
# ---------------------------------------------------------------------------
@router.post(
    "/species/export",
    tags=["species"],
    summary="Export detection results as JSON or CSV",
    description="Re-runs detection or accepts cached results and returns downloadable file",
)
async def export_results(format: str = "json"):
    """Export the last detection results in the requested format.

    This endpoint returns the most recent detection from history.
    """
    from services.database_service import get_history

    records = get_history(limit=1)
    if not records:
        raise not_found_error("No detection results to export")

    record = records[0]
    detections = json.loads(record.get("detections_json", "[]"))

    if format == "csv":
        # Build CSV
        lines = ["Common Name,Scientific Name,Taxonomic Group,Confidence,IBIS Status,Native Region,Habitat,Conservation Status"]
        for det in detections:
            lines.append(",".join([
                f'"{det.get("commonName", "")}"',
                f'"{det.get("scientificName", "")}"',
                f'"{det.get("taxonomicGroup", "")}"',
                str(det.get("confidence", "")),
                f'"{det.get("ibisStatus", "")}"',
                f'"{det.get("nativeRegion", "")}"',
                f'"{det.get("habitat", "")}"',
                f'"{det.get("conservationStatus", "")}"',
            ]))
        csv_content = "\n".join(lines)
        return StreamingResponse(
            io.BytesIO(csv_content.encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=ibis_detection.csv"},
        )
    else:
        # JSON export
        export_data = {
            "timestamp": record.get("timestamp"),
            "summary": record.get("summary"),
            "totalDetected": record.get("total_detected"),
            "processingTime": record.get("processing_time"),
            "detections": detections,
        }
        return StreamingResponse(
            io.BytesIO(json.dumps(export_data, indent=2).encode("utf-8")),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=ibis_detection.json"},
        )
