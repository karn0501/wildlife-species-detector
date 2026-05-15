"""Offline species database endpoints with pagination."""

import logging

from fastapi import APIRouter

from services.species_db_service import (
    search_species,
    get_all_species,
    get_species_by_group,
    get_species_count,
)

logger = logging.getLogger(__name__)

router = APIRouter()

DEFAULT_PAGE_SIZE = 50


@router.get("/species/database", tags=["species-db"], summary="Get offline species (paginated)")
async def list_all_species(page: int = 1, limit: int = DEFAULT_PAGE_SIZE):
    """Return species in the offline database with pagination."""
    species = get_all_species()
    total = len(species)
    start = (page - 1) * limit
    end = start + limit
    return {
        "species": species[start:end],
        "count": len(species[start:end]),
        "total": total,
        "page": page,
        "totalPages": (total + limit - 1) // limit,
    }


@router.get("/species/database/search", tags=["species-db"], summary="Search offline species database")
async def search_offline_species(q: str = "", page: int = 1, limit: int = DEFAULT_PAGE_SIZE):
    """Search species by name, group, or description with pagination."""
    if not q.strip():
        return {"results": [], "count": 0, "total": 0, "query": q, "page": 1, "totalPages": 0}
    all_results = search_species(q)
    total = len(all_results)
    start = (page - 1) * limit
    end = start + limit
    return {
        "results": all_results[start:end],
        "count": len(all_results[start:end]),
        "total": total,
        "query": q,
        "page": page,
        "totalPages": (total + limit - 1) // limit,
    }


@router.get("/species/database/groups", tags=["species-db"], summary="Get species count per group")
async def species_group_counts():
    """Return the number of species in each taxonomic group."""
    return {"groups": get_species_count()}


@router.get("/species/database/group/{group}", tags=["species-db"], summary="Get species by group (paginated)")
async def list_species_by_group(group: str, page: int = 1, limit: int = DEFAULT_PAGE_SIZE):
    """Return species in a specific taxonomic group with pagination."""
    all_species = get_species_by_group(group)
    total = len(all_species)
    start = (page - 1) * limit
    end = start + limit
    return {
        "group": group,
        "species": all_species[start:end],
        "count": len(all_species[start:end]),
        "total": total,
        "page": page,
        "totalPages": (total + limit - 1) // limit,
    }
