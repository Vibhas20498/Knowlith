"""Vector store status and diagnostics endpoints."""

from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool

from app.api.v1.dependencies import get_qdrant_collection_manager
from app.models.vector_store import VectorStoreStatusResponse
from app.services.vector_store import QdrantCollectionManager

router = APIRouter(prefix="/vector-store", tags=["vector-store"])


@router.get(
    "/status",
    response_model=VectorStoreStatusResponse,
    summary="Get Qdrant connection and collection status",
)
async def vector_store_status(
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
) -> VectorStoreStatusResponse:
    """Inspect Qdrant connectivity, mode, collection config, and stored point count."""
    return await run_in_threadpool(collection_manager.get_status)
