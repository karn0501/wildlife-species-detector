"""Integration tests for the full detection pipeline (#27).

Tests the upload → validate → (mock AI) → save → history flow end-to-end.
"""

import json
import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from main import app
from services.cache_service import clear_cache


client = TestClient(app)

# A minimal valid JPEG (magic bytes + padding)
VALID_JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200

# Mock AI response
MOCK_AI_RESPONSE = {
    "detections": [
        {
            "commonName": "Indian Peafowl",
            "scientificName": "Pavo cristatus",
            "taxonomicGroup": "Bird",
            "confidence": 0.95,
            "ibisStatus": "found",
            "description": "A large colorful bird",
            "habitat": "Forests and scrublands",
            "conservationStatus": "LC",
        }
    ],
    "imageAnalysisSummary": "A peacock displaying its feathers",
}


@pytest.fixture(autouse=True)
def _clear_cache():
    """Clear the file-based response cache between tests."""
    clear_cache()
    yield
    clear_cache()


class TestFullDetectionPipeline:
    """End-to-end detection pipeline tests."""

    @patch("api.routes.species._analyze", new_callable=AsyncMock)
    def test_full_pipeline_success(self, mock_analyze):
        """Upload → detect → save → verify in history."""
        mock_analyze.return_value = MOCK_AI_RESPONSE

        # Step 1: Upload and detect
        response = client.post(
            "/api/species/detect",
            files={"image": ("peacock.jpg", VALID_JPEG, "image/jpeg")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["totalDetected"] == 1
        assert data["detections"][0]["commonName"] == "Indian Peafowl"
        assert data["processingTime"] > 0

        # Step 2: Verify it was saved to history
        history_response = client.get("/api/history")
        assert history_response.status_code == 200
        history = history_response.json()["history"]
        assert len(history) > 0
        latest = history[0]
        assert latest["total_detected"] == 1

    @patch("api.routes.species._analyze", new_callable=AsyncMock)
    def test_detection_with_no_species(self, mock_analyze):
        """Handles AI returning zero detections."""
        mock_analyze.return_value = {
            "detections": [],
            "imageAnalysisSummary": "No animals found in this image",
        }
        response = client.post(
            "/api/species/detect",
            files={"image": ("landscape.jpg", VALID_JPEG, "image/jpeg")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["totalDetected"] == 0

    @patch("api.routes.species._analyze", new_callable=AsyncMock)
    def test_detection_ai_failure(self, mock_analyze):
        """Returns 500 on AI backend failure."""
        mock_analyze.side_effect = Exception("Model crashed")
        # Use unique image bytes to avoid cache hit
        unique_jpeg = b"\xff\xd8\xff\xe0" + b"\xab" * 200
        response = client.post(
            "/api/species/detect",
            files={"image": ("test_fail.jpg", unique_jpeg, "image/jpeg")},
        )
        assert response.status_code == 500

    def test_invalid_mime_rejected(self):
        """Non-image MIME types should be rejected."""
        response = client.post(
            "/api/species/detect",
            files={"image": ("test.txt", b"hello world", "text/plain")},
        )
        assert response.status_code == 400

    def test_magic_bytes_mismatch_rejected(self):
        """Files with wrong magic bytes should be rejected."""
        # Claim it's a JPEG but send PNG magic bytes
        response = client.post(
            "/api/species/detect",
            files={"image": ("fake.jpg", b"\x89PNG\r\n\x1a\n" + b"\x00" * 200, "image/jpeg")},
        )
        assert response.status_code == 400
        assert "genuine image" in response.json()["detail"]


class TestExportEndpoint:
    """Tests for the export endpoint (#5)."""

    @patch("api.routes.species._analyze", new_callable=AsyncMock)
    def test_export_json(self, mock_analyze):
        """Export most recent detection as JSON."""
        mock_analyze.return_value = MOCK_AI_RESPONSE
        # Create a detection first
        client.post(
            "/api/species/detect",
            files={"image": ("test.jpg", VALID_JPEG, "image/jpeg")},
        )
        # Export
        response = client.post("/api/species/export?format=json")
        assert response.status_code == 200
        assert "application/json" in response.headers.get("content-type", "")

    @patch("api.routes.species._analyze", new_callable=AsyncMock)
    def test_export_csv(self, mock_analyze):
        """Export most recent detection as CSV."""
        mock_analyze.return_value = MOCK_AI_RESPONSE
        client.post(
            "/api/species/detect",
            files={"image": ("test.jpg", VALID_JPEG, "image/jpeg")},
        )
        response = client.post("/api/species/export?format=csv")
        assert response.status_code == 200
        assert "text/csv" in response.headers.get("content-type", "")


class TestConfigEndpoint:
    """Tests for the config endpoint."""

    def test_config_returns_environment(self):
        response = client.get("/api/config")
        assert response.status_code == 200
        data = response.json()
        assert "environment" in data
        assert "ai_backend" in data
