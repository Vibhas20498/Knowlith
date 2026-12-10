"""FastAPI application entry point for Knowlith."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.api.routes.health import router as health_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=f"{settings.app_name} API",
        description=settings.app_tagline,
        version=settings.app_version,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Expose /health at the root as well as under versioned API prefix
    application.include_router(health_router, tags=["health"])
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
