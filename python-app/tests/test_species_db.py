"""Tests for the offline species database service."""

import pytest
from services.species_db_service import (
    search_species,
    get_all_species,
    get_species_by_group,
    get_species_count,
    lookup_species,
)


def test_get_all_species():
    """Should return a non-empty list of species."""
    species = get_all_species()
    assert len(species) > 50  # We have 70+ species
    assert all("commonName" in s for s in species)
    assert all("scientificName" in s for s in species)


def test_search_by_common_name():
    """Should find species by common name."""
    results = search_species("tiger")
    assert len(results) > 0
    names = [r["commonName"].lower() for r in results]
    assert any("tiger" in n for n in names)


def test_search_by_scientific_name():
    """Should find species by scientific name."""
    results = search_species("panthera")
    assert len(results) > 0


def test_search_case_insensitive():
    """Search should be case-insensitive."""
    upper = search_species("COBRA")
    lower = search_species("cobra")
    assert len(upper) == len(lower)
    assert len(upper) > 0


def test_search_empty_query():
    """Empty query should return no results."""
    results = search_species("")
    assert results == []


def test_get_species_by_group():
    """Should filter species by taxonomic group."""
    birds = get_species_by_group("Bird")
    assert len(birds) > 5
    assert all(s["taxonomicGroup"] == "Bird" for s in birds)

    mammals = get_species_by_group("Mammal")
    assert len(mammals) > 5
    assert all(s["taxonomicGroup"] == "Mammal" for s in mammals)


def test_get_species_count():
    """Should return counts for each group."""
    counts = get_species_count()
    assert "Mammal" in counts
    assert "Bird" in counts
    assert "Reptile" in counts
    assert "Insect" in counts
    assert "Amphibian" in counts
    assert "Arachnid" in counts
    assert all(v > 0 for v in counts.values())


def test_lookup_species_exact():
    """Should find species by exact common name."""
    species = lookup_species("Biocoloured Forest Frog")
    assert species is not None
    assert species["scientificName"] == "Clinotarsus Curtipes"
    assert species["taxonomicGroup"] == "Amphibian"


def test_lookup_species_not_found():
    """Should return None for non-existent species."""
    species = lookup_species("Unicorn")
    assert species is None


def test_lookup_species_case_insensitive():
    """Lookup should be case-insensitive."""
    species = lookup_species("biocoloured forest frog")
    assert species is not None
    assert species["commonName"] == "Biocoloured Forest Frog"
