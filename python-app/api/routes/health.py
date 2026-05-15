"""Health check endpoint — port of artifacts/api-server/src/routes/health.ts"""

from fastapi import APIRouter
from api.models.species import HealthStatus

router = APIRouter()


@router.get("/healthz", response_model=HealthStatus, tags=["health"])
async def health_check():
    """Returns server health status."""
    return HealthStatus(status="ok")
