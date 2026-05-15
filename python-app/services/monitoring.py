"""Request monitoring middleware.

Tracks request counts, response times, and error rates.
Exposes metrics via /api/metrics endpoint for health monitoring.
"""

import logging
import time
from collections import defaultdict
from typing import Any

logger = logging.getLogger(__name__)

# In-memory metrics (reset on restart — for basic monitoring)
_metrics = {
    "total_requests": 0,
    "total_errors": 0,
    "total_detections": 0,
    "total_species_found": 0,
    "avg_response_time_ms": 0.0,
    "response_times": [],   # Rolling window of last 100
    "endpoint_counts": defaultdict(int),
    "status_counts": defaultdict(int),
    "started_at": time.time(),
}

MAX_RESPONSE_TIME_WINDOW = 100


def record_request(path: str, status_code: int, duration_ms: float):
    """Record a request for monitoring."""
    _metrics["total_requests"] += 1
    _metrics["endpoint_counts"][path] += 1
    _metrics["status_counts"][str(status_code)] += 1

    if status_code >= 400:
        _metrics["total_errors"] += 1

    # Rolling average response time
    times = _metrics["response_times"]
    times.append(duration_ms)
    if len(times) > MAX_RESPONSE_TIME_WINDOW:
        times.pop(0)
    _metrics["avg_response_time_ms"] = sum(times) / len(times)


def record_detection(species_count: int):
    """Record a successful detection."""
    _metrics["total_detections"] += 1
    _metrics["total_species_found"] += species_count


def get_metrics() -> dict[str, Any]:
    """Get current monitoring metrics."""
    uptime = time.time() - _metrics["started_at"]
    hours = int(uptime // 3600)
    minutes = int((uptime % 3600) // 60)

    return {
        "uptime": f"{hours}h {minutes}m",
        "uptime_seconds": round(uptime),
        "total_requests": _metrics["total_requests"],
        "total_errors": _metrics["total_errors"],
        "error_rate": round(
            (_metrics["total_errors"] / max(_metrics["total_requests"], 1)) * 100, 1
        ),
        "total_detections": _metrics["total_detections"],
        "total_species_found": _metrics["total_species_found"],
        "avg_response_time_ms": round(_metrics["avg_response_time_ms"], 1),
        "endpoints": dict(_metrics["endpoint_counts"]),
        "status_codes": dict(_metrics["status_counts"]),
    }
