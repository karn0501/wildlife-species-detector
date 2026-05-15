"""Tests for the database service (save, get, delete, clear, gallery, search)."""

import json
import os
import pytest
import tempfile
from pathlib import Path
from unittest.mock import patch

# We need to mock the paths before importing
_test_dir = tempfile.mkdtemp()
_test_db = Path(_test_dir) / "test.db"
_test_uploads = Path(_test_dir) / "uploads"


@pytest.fixture(autouse=True)
def _mock_paths(tmp_path):
    """Use temporary paths for all database tests."""
    test_db = tmp_path / "test.db"
    test_uploads = tmp_path / "uploads"
    test_uploads.mkdir()

    with patch("services.database_service.DB_PATH", test_db), \
         patch("services.database_service.UPLOADS_DIR", test_uploads):
        from services.database_service import init_db
        init_db()
        yield


class TestInitDb:
    def test_creates_table(self, tmp_path):
        """Database init should create the detection_history table."""
        import sqlite3
        db_path = tmp_path / "test.db"
        with patch("services.database_service.DB_PATH", db_path):
            from services.database_service import init_db
            init_db()
        conn = sqlite3.connect(str(db_path))
        cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()
        assert "detection_history" in tables


class TestSaveDetection:
    def test_saves_and_retrieves(self):
        from services.database_service import save_detection, get_detection
        det_id = save_detection(
            image_bytes=b"\xff\xd8\xff\xe0" + b"\x00" * 100,
            original_filename="test.jpg",
            detections=[{"commonName": "Tiger", "scientificName": "Panthera tigris"}],
            summary="Test summary",
            total_detected=1,
            processing_time=1234.5,
        )
        assert det_id is not None
        record = get_detection(det_id)
        assert record is not None
        assert record["summary"] == "Test summary"
        assert record["total_detected"] == 1


class TestDeleteDetection:
    def test_delete_existing(self):
        from services.database_service import save_detection, delete_detection, get_detection
        det_id = save_detection(
            image_bytes=b"\x89PNG" + b"\x00" * 100,
            original_filename="test.png",
            detections=[],
            summary="Delete test",
            total_detected=0,
            processing_time=0,
        )
        assert delete_detection(det_id) is True
        assert get_detection(det_id) is None

    def test_delete_nonexistent(self):
        from services.database_service import delete_detection
        assert delete_detection("nonexistent") is False


class TestClearHistory:
    def test_clears_all(self):
        from services.database_service import save_detection, clear_history, get_history
        for i in range(3):
            save_detection(
                image_bytes=b"\xff\xd8\xff" + bytes([i]) * 100,
                original_filename=f"test_{i}.jpg",
                detections=[],
                summary=f"Test {i}",
                total_detected=0,
                processing_time=0,
            )
        count = clear_history()
        assert count == 3
        assert len(get_history()) == 0


class TestGetHistory:
    def test_returns_ordered(self):
        from services.database_service import save_detection, get_history
        save_detection(b"\xff" * 100, "a.jpg", [], "First", 0, 0)
        save_detection(b"\xfe" * 100, "b.jpg", [], "Second", 0, 0)
        records = get_history(limit=10)
        assert len(records) >= 2
        # Most recent first
        assert records[0]["summary"] == "Second"

    def test_pagination(self):
        from services.database_service import save_detection, get_history
        for i in range(5):
            save_detection(bytes([i]) * 100, f"{i}.jpg", [], f"Item {i}", 0, 0)
        page1 = get_history(limit=2, offset=0)
        page2 = get_history(limit=2, offset=2)
        assert len(page1) == 2
        assert len(page2) == 2


class TestSearchHistory:
    def test_search_finds_match(self):
        from services.database_service import save_detection, search_history
        save_detection(
            b"\xff" * 100, "tiger.jpg",
            [{"commonName": "Bengal Tiger"}],
            "Tiger found", 1, 100,
        )
        results = search_history("Tiger")
        assert len(results) >= 1

    def test_search_no_match(self):
        from services.database_service import search_history
        results = search_history("Unicorn_XYZ_NoMatch")
        assert len(results) == 0


class TestGallery:
    def test_gallery_flattens_detections(self):
        from services.database_service import save_detection, get_gallery
        save_detection(
            b"\xff" * 100, "multi.jpg",
            [{"commonName": "Tiger", "taxonomicGroup": "Mammal"},
             {"commonName": "Peacock", "taxonomicGroup": "Bird"}],
            "Multiple species", 2, 200,
        )
        gallery = get_gallery()
        names = [g["commonName"] for g in gallery]
        assert "Tiger" in names
        assert "Peacock" in names
