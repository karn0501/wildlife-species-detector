"""Gemini AI service for wildlife species detection.

Port of the core logic from artifacts/api-server/src/routes/species/index.ts
— the system prompt, image analysis, and JSON parsing are preserved exactly.
"""

import base64
import json
import logging
import re
from typing import Any

import google.generativeai as genai

from config import get_gemini_api_key
from services.prompts import SYSTEM_PROMPT, USER_PROMPT

logger = logging.getLogger(__name__)


def _parse_gemini_response(content: str) -> dict[str, Any]:
    """Parse the Gemini response, stripping markdown code fences if present."""
    # Strip markdown code fences
    cleaned = re.sub(r"```json\s*", "", content)
    cleaned = re.sub(r"```\s*", "", cleaned)

    # Extract JSON object
    json_match = re.search(r"\{[\s\S]*\}", cleaned)
    if not json_match:
        raise ValueError("No JSON found in Gemini response")

    return json.loads(json_match.group(0))


async def analyze_image_gemini(image_bytes: bytes, mime_type: str) -> dict[str, Any]:
    """Analyze an image using Gemini and return species detection results.

    Uses round-robin API key rotation for higher rate limits.
    """
    import asyncio
    
    # Get the next API key (rotates automatically)
    api_key = get_gemini_api_key()
    genai.configure(api_key=api_key)

    model = genai.GenerativeModel(
        "gemini-flash-latest",  # Alias for best available flash model with proper free tier
        generation_config=genai.types.GenerationConfig(
            temperature=0.1,
            top_p=0.8,
            top_k=40,
            max_output_tokens=4096,
        ),
    )

    # Convert image to base64 for the Gemini API
    image_b64 = base64.b64encode(image_bytes).decode("utf-8")

    logger.info("Sending image to Gemini for analysis (size=%d, mime=%s)", len(image_bytes), mime_type)

    try:
        # Run the synchronous generate_content in a thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: model.generate_content([
                SYSTEM_PROMPT,
                {
                    "mime_type": mime_type,
                    "data": image_b64,
                },
                USER_PROMPT,
            ])
        )
    except Exception as e:
        logger.error("Gemini API error: %s", e, exc_info=True)
        raise ConnectionError(f"Failed to connect to Gemini API: {str(e)}")

    content = response.text
    if not content:
        raise ValueError("No response content from Gemini")

    logger.debug("Gemini raw response length: %d chars", len(content))

    parsed = _parse_gemini_response(content)

    detection_count = len(parsed.get("detections", []))
    logger.info("Gemini analysis complete: %d detection(s)", detection_count)

    return parsed
