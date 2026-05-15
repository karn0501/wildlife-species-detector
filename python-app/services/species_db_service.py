"""Offline species database service.

Provides instant lookups from a local JSON database of 6,887 Indian
subcontinent species — no AI needed, zero latency.

Uses lazy loading and caches the database in memory after first load.
"""

import json
import logging
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Load the species database once at module level
_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "species_db.json"
_species_db: list[dict[str, Any]] = []
_search_index: dict[str, list[int]] = {}  # Indexed terms -> list of species indices


def _load_db():
    """Load species database from JSON file and build search index."""
    global _species_db, _search_index
    if not _species_db:
        try:
            with open(_DB_PATH, "r", encoding="utf-8") as f:
                _species_db = json.load(f)
            _build_search_index()
            logger.info("Loaded offline species database: %d species", len(_species_db))
        except FileNotFoundError:
            logger.error("Species database not found at %s", _DB_PATH)
            _species_db = []
        except json.JSONDecodeError as e:
            logger.error("Failed to parse species database: %s", e)
            _species_db = []


def _build_search_index():
    """Build an inverted index for faster search (#16)."""
    global _search_index
    _search_index.clear()
    for idx, species in enumerate(_species_db):
        # Index common name words
        common = species.get("commonName", "").lower()
        for word in common.split():
            _search_index.setdefault(word, []).append(idx)
        # Index scientific name words
        scientific = species.get("scientificName", "").lower()
        for word in scientific.split():
            _search_index.setdefault(word, []).append(idx)
        # Index group
        group = species.get("taxonomicGroup", "").lower()
        if group:
            _search_index.setdefault(group, []).append(idx)


def search_species(query: str) -> list[dict[str, Any]]:
    """Search the offline species database by common name or scientific name.

    Uses an indexed search for better performance with large datasets (#16).

    Args:
        query: Search term (case-insensitive partial match).

    Returns:
        List of matching species records.
    """
    _load_db()
    q = query.lower().strip()
    if not q:
        return []

    # Try indexed word search first for exact word matches
    words = q.split()
    if words:
        # Find species matching all words (intersection)
        matching_indices: set[int] | None = None
        for word in words:
            word_matches: set[int] = set()
            for indexed_word, indices in _search_index.items():
                if word in indexed_word:
                    word_matches.update(indices)
            if matching_indices is None:
                matching_indices = word_matches
            else:
                matching_indices &= word_matches

        if matching_indices:
            return [_species_db[i] for i in sorted(matching_indices)]

    # Fallback to full scan for partial matches
    results = []
    for species in _species_db:
        common = species.get("commonName", "").lower()
        scientific = species.get("scientificName", "").lower()
        group = species.get("taxonomicGroup", "").lower()
        description = species.get("description", "").lower()

        if q in common or q in scientific or q in group or q in description:
            results.append(species)

    return results


def get_all_species() -> list[dict[str, Any]]:
    """Return all species in the offline database."""
    _load_db()
    return list(_species_db)


def get_species_by_group(group: str) -> list[dict[str, Any]]:
    """Get all species in a taxonomic group.

    Args:
        group: Taxonomic group name (e.g. "Bird", "Mammal").

    Returns:
        List of species in that group.
    """
    _load_db()
    g = group.strip()
    return [s for s in _species_db if s.get("taxonomicGroup", "").lower() == g.lower()]


def get_species_count() -> dict[str, int]:
    """Get count of species per taxonomic group."""
    _load_db()
    counts: dict[str, int] = {}
    for species in _species_db:
        group = species.get("taxonomicGroup", "Unknown")
        counts[group] = counts.get(group, 0) + 1
    return counts


def lookup_species(common_name: str) -> Optional[dict[str, Any]]:
    """Look up a specific species by exact common name.

    Args:
        common_name: The exact common name to look up.

    Returns:
        The species record if found, None otherwise.
    """
    _load_db()
    cn = common_name.lower().strip()
    for species in _species_db:
        if species.get("commonName", "").lower() == cn:
            return species
    return None
