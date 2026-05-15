"""Pydantic models for the species detection API.

Direct port of the Zod schemas from lib/api-zod/src/generated/api.ts
and the TypeScript interfaces from lib/api-client-react/src/generated/api.schemas.ts
"""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TaxonomicGroup(str, Enum):
    """Taxonomic groups recognized by the IBIS portal."""
    MAMMAL = "Mammal"
    REPTILE = "Reptile"
    INSECT = "Insect"
    BIRD = "Bird"
    AMPHIBIAN = "Amphibian"
    ARACHNID = "Arachnid"
    HUMAN = "Human"
    UNKNOWN = "Unknown"


class IbisStatus(str, Enum):
    """Whether the species is in the IBIS portal records."""
    FOUND = "found"
    NOT_IN_RECORD = "not_in_record"


class DetectedSpecies(BaseModel):
    """A single species detected in an image."""
    common_name: str = Field(..., alias="commonName", description="Common name of the species")
    scientific_name: str = Field(..., alias="scientificName", description="Scientific name (binomial nomenclature)")
    taxonomic_group: TaxonomicGroup = Field(..., alias="taxonomicGroup", description="Taxonomic classification")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score between 0 and 1")
    ibis_status: IbisStatus = Field(..., alias="ibisStatus", description="Whether the species is in the IBIS portal records")
    description: Optional[str] = Field(None, description="Brief description of the species")
    habitat: Optional[str] = Field(None, description="Typical habitat in Indian subcontinent")
    conservation_status: Optional[str] = Field(None, alias="conservationStatus", description="IUCN conservation status if applicable")
    native_region: Optional[str] = Field(None, alias="nativeRegion", description="Native geographic region or countries where the species is primarily found")

    model_config = {"populate_by_name": True}


class SpeciesDetectionResult(BaseModel):
    """Complete result from the species detection endpoint."""
    detections: list[DetectedSpecies] = Field(..., description="List of detected species")
    total_detected: int = Field(..., alias="totalDetected", description="Total number of species/entities detected")
    image_analysis_summary: str = Field(..., alias="imageAnalysisSummary", description="Overall summary of what was found in the image")
    processing_time: float = Field(..., alias="processingTime", description="Time taken to process the image in milliseconds")

    model_config = {"populate_by_name": True}


class ErrorResponse(BaseModel):
    """Standard error response."""
    error: str


class HealthStatus(BaseModel):
    """Health check response."""
    status: str
