"""Health check endpoint."""

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter()


@router.get("/health", summary="Service health check")
def health_check(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Return basic service health and metadata."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "tagline": settings.app_tagline,
        "version": settings.app_version,
        "environment": settings.app_env,
    }
