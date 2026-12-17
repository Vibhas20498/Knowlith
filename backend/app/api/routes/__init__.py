"""API route modules."""

from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.v1.endpoints.documents import router as documents_router
from app.api.v1.endpoints.retrieval import router as retrieval_router
from app.api.v1.endpoints.search import router as search_router
from app.api.v1.endpoints.vector_store import router as vector_store_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(documents_router)
api_router.include_router(search_router)
api_router.include_router(retrieval_router)
api_router.include_router(vector_store_router)
