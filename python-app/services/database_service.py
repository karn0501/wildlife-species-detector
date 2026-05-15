"""SQLite database service for detection history and image gallery.

Stores past detections with their uploaded images for browsing and search.
Uses connection pooling for better performance and concurrency.
"""

import json
import logging
import shutil
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from services.connection_pool import init_pool, get_pool

logger = logging.getLogger(__name__)

# Database & uploads location
BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "ibis_history.db"
UPLOADS_DIR = BASE_DIR / "data" / "uploads"


def _ensure_dirs():
    """Ensure data directories exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def init_db():
    """Initialize the database schema and connection pool."""
    _ensure_dirs()
    
    # Initialize connection pool
    init_pool(DB_PATH, pool_size=5)
    
    # Create schema
    pool = get_pool()
    with pool.connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS detection_history (
                id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                image_filename TEXT NOT NULL,
                image_original_name TEXT,
                detections_json TEXT NOT NULL,
                summary TEXT,
                total_detected INTEGER DEFAULT 0,
                processing_time REAL DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON detection_history(timestamp DESC)
        """)
        # Add full-text search index for better search performance
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS detection_search 
            USING fts5(id, common_names, scientific_names, content=detection_history)
        """)
        conn.commit()
        logger.info("Database initialized at %s", DB_PATH)


def save_detection(
    image_bytes: bytes,
    original_filename: str,
    detections: list[dict],
    summary: str,
    total_detected: int,
    processing_time: float,
) -> str:
    """Save a detection result with its image to history.

    Returns:
        The unique ID of the saved detection.
    """
    _ensure_dirs()

    # Generate unique ID and filename
    detection_id = str(uuid.uuid4())[:8]
    ext = Path(original_filename).suffix or ".jpg"
    image_filename = f"{detection_id}{ext}"
    image_path = UPLOADS_DIR / image_filename

    # Save image to disk
    with open(image_path, "wb") as f:
        f.write(image_bytes)

    # Extract names for search index
    common_names = " ".join(d.get("commonName", "") for d in detections)
    scientific_names = " ".join(d.get("scientificName", "") for d in detections)

    pool = get_pool()
    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO detection_history
            (id, timestamp, image_filename, image_original_name, detections_json, summary, total_detected, processing_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                detection_id,
                datetime.now(timezone.utc).isoformat(),
                image_filename,
                original_filename,
                json.dumps(detections),
                summary,
                total_detected,
                processing_time,
            ),
        )
        # Update search index
        conn.execute(
            """
            INSERT INTO detection_search(id, common_names, scientific_names)
            VALUES (?, ?, ?)
            """,
            (detection_id, common_names, scientific_names),
        )
        conn.commit()
        logger.info("Saved detection %s with %d species", detection_id, total_detected)

    return detection_id


def get_history(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """Get detection history, most recent first."""
    pool = get_pool()
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT * FROM detection_history ORDER BY timestamp DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [dict(row) for row in rows]


def get_detection(detection_id: str) -> Optional[dict[str, Any]]:
    """Get a specific detection by ID."""
    pool = get_pool()
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT * FROM detection_history WHERE id = ?", (detection_id,)
        ).fetchone()
        return dict(row) if row else None


def delete_detection(detection_id: str) -> bool:
    """Delete a detection and its image."""
    pool = get_pool()
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT image_filename FROM detection_history WHERE id = ?",
            (detection_id,),
        ).fetchone()

        if not row:
            return False

        # Delete image file
        image_path = UPLOADS_DIR / row["image_filename"]
        if image_path.exists():
            image_path.unlink()

        # Delete from database and search index
        conn.execute("DELETE FROM detection_history WHERE id = ?", (detection_id,))
        conn.execute("DELETE FROM detection_search WHERE id = ?", (detection_id,))
        conn.commit()
        logger.info("Deleted detection %s", detection_id)
        return True


def clear_history() -> int:
    """Clear all history and uploaded images. Returns number of records deleted."""
    pool = get_pool()
    with pool.connection() as conn:
        count = conn.execute("SELECT COUNT(*) FROM detection_history").fetchone()[0]
        conn.execute("DELETE FROM detection_history")
        conn.execute("DELETE FROM detection_search")
        conn.commit()

        # Clear uploads directory
        if UPLOADS_DIR.exists():
            shutil.rmtree(UPLOADS_DIR)
            UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

        logger.info("Cleared %d detection records", count)
        return count


def get_gallery(limit: int = 50) -> list[dict[str, Any]]:
    """Get gallery of all detected species with their images."""
    pool = get_pool()
    with pool.connection() as conn:
        rows = conn.execute(
            "SELECT id, timestamp, image_filename, detections_json, summary FROM detection_history ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        ).fetchall()

        gallery = []
        for row in rows:
            detections = json.loads(row["detections_json"])
            for det in detections:
                gallery.append({
                    "detection_id": row["id"],
                    "timestamp": row["timestamp"],
                    "image_filename": row["image_filename"],
                    "commonName": det.get("commonName", "Unknown"),
                    "scientificName": det.get("scientificName", ""),
                    "taxonomicGroup": det.get("taxonomicGroup", "Unknown"),
                    "ibisStatus": det.get("ibisStatus", "not_in_record"),
                    "description": det.get("description"),
                    "habitat": det.get("habitat"),
                    "conservationStatus": det.get("conservationStatus"),
                })
        return gallery


def search_history(query: str) -> list[dict[str, Any]]:
    """Search detection history by species name using FTS5 full-text search.
    
    Args:
        query: Search query (sanitized automatically by FTS5)
    
    Returns:
        List of matching detection records
    """
    if not query or not query.strip():
        return []
    
    # FTS5 handles query sanitization internally, preventing SQL injection
    pool = get_pool()
    with pool.connection() as conn:
        try:
            # Use FTS5 full-text search for better performance
            rows = conn.execute(
                """
                SELECT h.* FROM detection_history h
                INNER JOIN detection_search s ON h.id = s.id
                WHERE detection_search MATCH ?
                ORDER BY h.timestamp DESC LIMIT 50
                """,
                (query.strip(),),
            ).fetchall()
            return [dict(row) for row in rows]
        except sqlite3.OperationalError:
            # Fallback to LIKE if FTS5 query syntax is invalid
            logger.warning("FTS5 search failed, falling back to LIKE search")
            rows = conn.execute(
                """
                SELECT * FROM detection_history 
                WHERE detections_json LIKE ? 
                ORDER BY timestamp DESC LIMIT 50
                """,
                (f"%{query.strip()}%",),
            ).fetchall()
            return [dict(row) for row in rows]
