"""FastAPI application entry point for Knowlith."""

import os

# Keep OpenBLAS/OMP/MKL thread buffers compact on Windows systems with tight virtual commit space.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.api.routes.health import router as health_router
from app.api.v1.dependencies import (
    shutdown_bm25_lexical_store,
    shutdown_cross_encoder_reranker,
    shutdown_embedding_model_manager,
    shutdown_qdrant_client_manager,
)
from app.core.config import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Manage startup and graceful shutdown of shared application resources."""
    yield
    shutdown_bm25_lexical_store()
    shutdown_qdrant_client_manager()
    shutdown_cross_encoder_reranker()
    shutdown_embedding_model_manager()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=f"{settings.app_name} API",
        description=settings.app_tagline,
        version=settings.app_version,
        lifespan=lifespan,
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
