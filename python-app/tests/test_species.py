"""Tests for species detection endpoint validation."""

import pytest
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


def test_detect_no_file():
    """Should return 422 when no file is provided."""
    response = client.post("/api/species/detect")
    assert response.status_code == 422


def test_detect_invalid_mime_type():
    """Should reject non-image file types."""
    response = client.post(
        "/api/species/detect",
        files={"image": ("test.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 400
    assert "Only JPEG" in response.json()["detail"]


def test_detect_empty_file():
    """Should reject an empty image file."""
    response = client.post(
        "/api/species/detect",
        files={"image": ("test.jpg", b"", "image/jpeg")},
    )
    assert response.status_code == 400
    assert "No image" in response.json()["detail"]
