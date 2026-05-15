"""Ollama local AI service for wildlife species detection.

Runs a vision model (LLaVA, llama3.2-vision, etc.) entirely on your machine.
Zero cost, zero rate limits, complete privacy.

Requires: Ollama installed and running (https://ollama.com)
"""

import base64
import json
import logging
import re
from typing import Any

import httpx

from config import OLLAMA_BASE_URL, OLLAMA_MODEL
from services.prompts import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger(__name__)


def _parse_response(content: str) -> dict[str, Any]:
    """Parse the model response, handling various LLaVA output formats.

    LLaVA can return JSON in many ways — with markdown fences, extra text
    before/after, partial fields, etc. This parser is intentionally lenient.
    """
    # Strip markdown code fences
    cleaned = re.sub(r"```(?:json)?\s*", "", content)
    cleaned = cleaned.strip()

    # Try direct JSON parse first
    try:
        result = json.loads(cleaned)
        return _normalize_result(result)
    except json.JSONDecodeError:
        pass

    # Try extracting JSON object from surrounding text
    json_match = re.search(r"\{[\s\S]*\}", cleaned)
    if json_match:
        try:
            result = json.loads(json_match.group(0))
            return _normalize_result(result)
        except json.JSONDecodeError:
            pass

    # Try extracting JSON array (some models return just the detections array)
    array_match = re.search(r"\[[\s\S]*\]", cleaned)
    if array_match:
        try:
            detections = json.loads(array_match.group(0))
            if isinstance(detections, list):
                return {"detections": detections, "imageAnalysisSummary": "Species detected in image"}
        except json.JSONDecodeError:
            pass

    # Last resort — try to extract species info from plain text
    logger.warning("Could not parse JSON from model response, attempting text extraction")
    logger.debug("Raw response: %s", content[:500])

    # Create a fallback detection from any recognizable text
    return {
        "detections": [{
            "commonName": "Unknown Species",
            "scientificName": "Unknown",
            "taxonomicGroup": "Unknown",
            "confidence": 0.3,
            "ibisStatus": "not_in_record",
            "description": content[:200].strip() if content else "Could not identify species",
            "habitat": None,
            "conservationStatus": None,
        }],
        "imageAnalysisSummary": "AI analysis returned non-standard format. Manual review recommended.",
    }


def _normalize_result(result: dict) -> dict[str, Any]:
    """Normalize parsed JSON to ensure all expected fields exist."""
    if not isinstance(result, dict):
        return {"detections": [], "imageAnalysisSummary": "Invalid response format"}

    detections = result.get("detections", [])
    if not isinstance(detections, list):
        detections = []

    # Normalize each detection
    normalized = []
    for det in detections:
        if not isinstance(det, dict):
            continue
        normalized.append({
            "commonName": det.get("commonName") or det.get("common_name") or "Unknown",
            "scientificName": det.get("scientificName") or det.get("scientific_name") or "Unknown",
            "taxonomicGroup": det.get("taxonomicGroup") or det.get("taxonomic_group") or "Unknown",
            "confidence": min(max(float(det.get("confidence", 0.5)), 0.0), 1.0),
            "ibisStatus": det.get("ibisStatus") or det.get("ibis_status") or "not_in_record",
            "description": det.get("description"),
            "habitat": det.get("habitat"),
            "conservationStatus": det.get("conservationStatus") or det.get("conservation_status"),
        })

    return {
        "detections": normalized,
        "imageAnalysisSummary": result.get("imageAnalysisSummary")
            or result.get("image_analysis_summary")
            or "Analysis complete",
    }


async def check_ollama_health() -> bool:
    """Check if Ollama is running and the model is available.

    Returns True if healthy, False otherwise. Used at startup.
    """
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
            response = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            if response.status_code != 200:
                return False
            data = response.json()
            models = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
            if OLLAMA_MODEL.split(":")[0] not in models:
                logger.warning(
                    "Model '%s' not found in Ollama. Available: %s. "
                    "Pull it with: ollama pull %s",
                    OLLAMA_MODEL, ", ".join(models) or "(none)", OLLAMA_MODEL,
                )
                return False
            return True
    except Exception:
        return False


async def analyze_image_ollama(image_bytes: bytes, mime_type: str) -> dict[str, Any]:
    """Analyze an image using a local Ollama vision model.

    Args:
        image_bytes: Raw image file bytes.
        mime_type: MIME type of the image (e.g. "image/jpeg").

    Returns:
        Parsed dict with 'detections' and 'imageAnalysisSummary'.

    Raises:
        ValueError: If the model response cannot be parsed.
        Exception: If the Ollama API call fails.
    """
    # Convert image to base64 for the Ollama API
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    logger.info(
        "Sending image to Ollama (%s) for analysis (size=%d, mime=%s)",
        OLLAMA_MODEL, len(image_bytes), mime_type,
    )

    # Build the Ollama /api/generate request
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": f"{SYSTEM_PROMPT}\n\n{USER_PROMPT}",
        "images": [image_b64],
        "stream": False,
        "options": {
            "temperature": 0.1,
            "num_predict": 4096,
        },
    }

    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        try:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json=payload,
            )
            response.raise_for_status()
        except httpx.ConnectError:
            raise ConnectionError(
                f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
                "Make sure Ollama is installed and running: https://ollama.com"
            )
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(
                    f"Model '{OLLAMA_MODEL}' not found. "
                    f"Pull it first: ollama pull {OLLAMA_MODEL}"
                )
            raise

    result = response.json()
    content = result.get("response", "")

    if not content:
        raise ValueError("No response content from Ollama")

    logger.debug("Ollama raw response length: %d chars", len(content))

    parsed = _parse_response(content)

    detection_count = len(parsed.get("detections", []))
    logger.info("Ollama analysis complete: %d detection(s)", detection_count)

    return parsed
