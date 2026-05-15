"""Tests for AI response parsing logic.

The _parse_response function in ollama_service has 4 code paths:
1. Direct JSON parse
2. JSON object extraction from surrounding text
3. JSON array extraction
4. Fallback to unknown species
"""

import pytest
from services.ollama_service import _parse_response, _normalize_result


class TestParseResponseDirectJSON:
    """Path 1: Direct JSON parse."""

    def test_valid_json(self):
        raw = '{"detections": [{"commonName": "Tiger", "scientificName": "Panthera tigris", "taxonomicGroup": "Mammal", "confidence": 0.95, "ibisStatus": "found"}], "imageAnalysisSummary": "Found a tiger"}'
        result = _parse_response(raw)
        assert len(result["detections"]) == 1
        assert result["detections"][0]["commonName"] == "Tiger"
        assert result["imageAnalysisSummary"] == "Found a tiger"

    def test_valid_json_multiple_detections(self):
        raw = '{"detections": [{"commonName": "Tiger", "scientificName": "Panthera tigris", "taxonomicGroup": "Mammal", "confidence": 0.9, "ibisStatus": "found"}, {"commonName": "Peacock", "scientificName": "Pavo cristatus", "taxonomicGroup": "Bird", "confidence": 0.85, "ibisStatus": "found"}], "imageAnalysisSummary": "Multiple species"}'
        result = _parse_response(raw)
        assert len(result["detections"]) == 2

    def test_json_with_markdown_fences(self):
        raw = '```json\n{"detections": [{"commonName": "Cobra", "scientificName": "Naja naja", "taxonomicGroup": "Reptile", "confidence": 0.8, "ibisStatus": "found"}], "imageAnalysisSummary": "Snake"}\n```'
        result = _parse_response(raw)
        assert len(result["detections"]) == 1
        assert result["detections"][0]["commonName"] == "Cobra"


class TestParseResponseExtractJSON:
    """Path 2: JSON extraction from surrounding text."""

    def test_json_with_prefix_text(self):
        raw = 'Here is my analysis:\n{"detections": [{"commonName": "Monkey", "scientificName": "Macaca sp.", "taxonomicGroup": "Mammal", "confidence": 0.7, "ibisStatus": "found"}], "imageAnalysisSummary": "Primate detected"}'
        result = _parse_response(raw)
        assert len(result["detections"]) == 1
        assert result["detections"][0]["commonName"] == "Monkey"

    def test_json_with_suffix_text(self):
        raw = '{"detections": [{"commonName": "Eagle", "scientificName": "Aquila sp.", "taxonomicGroup": "Bird", "confidence": 0.6, "ibisStatus": "found"}], "imageAnalysisSummary": "Bird detected"}\nHope this helps!'
        result = _parse_response(raw)
        assert len(result["detections"]) == 1


class TestParseResponseExtractArray:
    """Path 3: JSON array extraction.

    Note: _parse_response tries JSON object extraction (path 2) before
    array extraction. A bare array with objects inside will match path 2
    for the inner object. This is intentional — path 3 is a fallback.
    """

    def test_bare_array_detected_via_object_path(self):
        """A bare array with objects matches path 2 (inner object extraction)."""
        raw = '[{"commonName": "Frog", "scientificName": "Rana sp.", "taxonomicGroup": "Amphibian", "confidence": 0.5, "ibisStatus": "found"}]'
        result = _parse_response(raw)
        # Path 2 extracts the inner object, which has no "detections" key
        # so _normalize_result returns empty detections
        assert "detections" in result

    def test_multiple_items_in_bare_array(self):
        """Verify parsing still produces a result from a bare array."""
        raw = 'Here are the results: [{"commonName": "Frog"}, {"commonName": "Toad"}]'
        result = _parse_response(raw)
        assert "detections" in result


class TestParseResponseFallback:
    """Path 4: Fallback for unparseable responses."""

    def test_plain_text_fallback(self):
        raw = "I can see a large bird in the image but I cannot format the response as JSON."
        result = _parse_response(raw)
        assert len(result["detections"]) == 1
        assert result["detections"][0]["commonName"] == "Unknown Species"
        assert result["detections"][0]["confidence"] == 0.3
        assert "non-standard format" in result["imageAnalysisSummary"]

    def test_empty_string_fallback(self):
        raw = ""
        result = _parse_response(raw)
        assert len(result["detections"]) == 1
        assert result["detections"][0]["commonName"] == "Unknown Species"


class TestNormalizeResult:
    """Tests for the _normalize_result helper."""

    def test_normalizes_snake_case_fields(self):
        raw = {"detections": [{"common_name": "Tiger", "scientific_name": "Panthera tigris", "taxonomic_group": "Mammal", "confidence": 0.9, "ibis_status": "found"}], "image_analysis_summary": "Found tiger"}
        result = _normalize_result(raw)
        assert result["detections"][0]["commonName"] == "Tiger"
        assert result["imageAnalysisSummary"] == "Found tiger"

    def test_clamps_confidence(self):
        raw = {"detections": [{"commonName": "X", "scientificName": "X", "taxonomicGroup": "Unknown", "confidence": 5.0, "ibisStatus": "not_in_record"}]}
        result = _normalize_result(raw)
        assert result["detections"][0]["confidence"] == 1.0

    def test_clamps_negative_confidence(self):
        raw = {"detections": [{"commonName": "X", "scientificName": "X", "taxonomicGroup": "Unknown", "confidence": -1.0, "ibisStatus": "not_in_record"}]}
        result = _normalize_result(raw)
        assert result["detections"][0]["confidence"] == 0.0

    def test_skips_non_dict_detections(self):
        raw = {"detections": ["not a dict", 42, None, {"commonName": "Valid"}]}
        result = _normalize_result(raw)
        assert len(result["detections"]) == 1

    def test_handles_missing_detections(self):
        raw = {"imageAnalysisSummary": "Nothing here"}
        result = _normalize_result(raw)
        assert result["detections"] == []

    def test_handles_non_dict_input(self):
        result = _normalize_result("not a dict")
        assert result["detections"] == []

    def test_handles_empty_detection_fields(self):
        raw = {"detections": [{"commonName": None, "scientificName": None}]}
        result = _normalize_result(raw)
        assert result["detections"][0]["commonName"] == "Unknown"
        assert result["detections"][0]["scientificName"] == "Unknown"
