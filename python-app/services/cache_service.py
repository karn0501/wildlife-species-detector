"""File-based response cache for AI detection results.

Persists cached responses to disk so they survive server restarts.
Uses SHA-256 image hashing for deduplication.
"""

import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
CACHE_TTL_SECONDS = 86400  # 24 hours
MAX_CACHE_ENTRIES = 200


def _ensure_cache_dir():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)


def get_image_hash(image_bytes: bytes) -> str:
    """Generate a SHA-256 hash for image deduplication."""
    return hashlib.sha256(image_bytes).hexdigest()


def get_cached_response(image_hash: str) -> Optional[dict[str, Any]]:
    """Get a cached AI response by image hash.

    Returns None if not found or expired.
    """
    cache_file = CACHE_DIR / f"{image_hash}.json"
    if not cache_file.exists():
        return None

    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        # Check TTL
        cached_at = data.get("_cached_at", 0)
        if time.time() - cached_at > CACHE_TTL_SECONDS:
            cache_file.unlink(missing_ok=True)
            logger.debug("Cache expired for %s", image_hash[:8])
            return None
        logger.info("Cache hit for image %s", image_hash[:8])
        return data.get("response")
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Cache read error for %s: %s", image_hash[:8], e)
        return None


def set_cached_response(image_hash: str, response: dict[str, Any]) -> None:
    """Cache an AI response to disk.

    Evicts oldest entries if cache exceeds MAX_CACHE_ENTRIES.
    """
    _ensure_cache_dir()

    # Evict oldest entries if at capacity
    _evict_if_needed()

    cache_file = CACHE_DIR / f"{image_hash}.json"
    try:
        data = {"_cached_at": time.time(), "response": response}
        cache_file.write_text(json.dumps(data), encoding="utf-8")
        logger.debug("Cached response for image %s", image_hash[:8])
    except OSError as e:
        logger.warning("Cache write error: %s", e)


def _evict_if_needed():
    """Remove oldest cache entries if over limit."""
    try:
        cache_files = sorted(CACHE_DIR.glob("*.json"), key=lambda f: f.stat().st_mtime)
        while len(cache_files) >= MAX_CACHE_ENTRIES:
            oldest = cache_files.pop(0)
            oldest.unlink(missing_ok=True)
            logger.debug("Evicted cache entry: %s", oldest.name[:8])
    except OSError:
        pass


def clear_cache() -> int:
    """Clear all cached responses. Returns count of entries cleared."""
    count = 0
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            f.unlink(missing_ok=True)
            count += 1
    logger.info("Cleared %d cache entries", count)
    return count


def get_cache_stats() -> dict[str, Any]:
    """Get cache statistics for monitoring."""
    if not CACHE_DIR.exists():
        return {"entries": 0, "size_bytes": 0, "max_entries": MAX_CACHE_ENTRIES}

    files = list(CACHE_DIR.glob("*.json"))
    total_size = sum(f.stat().st_size for f in files)
    return {
        "entries": len(files),
        "size_bytes": total_size,
        "size_mb": round(total_size / (1024 * 1024), 2),
        "max_entries": MAX_CACHE_ENTRIES,
        "ttl_hours": CACHE_TTL_SECONDS // 3600,
    }
