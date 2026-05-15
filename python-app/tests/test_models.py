"""Tests for Pydantic data models."""

import pytest
from api.models.species import (
    DetectedSpecies,
    SpeciesDetectionResult,
    TaxonomicGroup,
    IbisStatus,
    HealthStatus,
)


def test_detected_species_valid():
    """Should create a valid DetectedSpecies from alias fields."""
    species = DetectedSpecies(
        commonName="Bengal Tiger",
        scientificName="Panthera tigris tigris",
        taxonomicGroup="Mammal",
        confidence=0.95,
        ibisStatus="found",
        description="A large cat",
        habitat="Forests",
        conservationStatus="EN",
    )
    assert species.common_name == "Bengal Tiger"
    assert species.taxonomic_group == TaxonomicGroup.MAMMAL
    assert species.ibis_status == IbisStatus.FOUND
    assert species.confidence == 0.95


def test_detected_species_minimal():
    """Should create species with only required fields."""
    species = DetectedSpecies(
        commonName="Unknown Bird",
        scientificName="Unknown sp.",
        taxonomicGroup="Bird",
        confidence=0.5,
        ibisStatus="not_in_record",
    )
    assert species.description is None
    assert species.habitat is None
    assert species.conservation_status is None


def test_detected_species_invalid_confidence():
    """Should reject confidence outside 0-1 range."""
    with pytest.raises(Exception):
        DetectedSpecies(
            commonName="Test",
            scientificName="Test sp.",
            taxonomicGroup="Bird",
            confidence=1.5,
            ibisStatus="found",
        )


def test_detection_result():
    """Should create a valid SpeciesDetectionResult."""
    result = SpeciesDetectionResult(
        detections=[],
        totalDetected=0,
        imageAnalysisSummary="No species found",
        processingTime=123.4,
    )
    assert result.total_detected == 0
    assert result.processing_time == 123.4


def test_health_status():
    """Should create a valid HealthStatus."""
    status = HealthStatus(status="ok")
    assert status.status == "ok"


def test_taxonomic_group_values():
    """All expected taxonomic groups should be defined."""
    groups = [g.value for g in TaxonomicGroup]
    assert "Mammal" in groups
    assert "Bird" in groups
    assert "Reptile" in groups
    assert "Insect" in groups
    assert "Amphibian" in groups
    assert "Arachnid" in groups
    assert "Human" in groups
    assert "Unknown" in groups
