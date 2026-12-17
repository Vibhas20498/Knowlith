"""Semantic similarity search endpoints."""

from fastapi import APIRouter, Depends, HTTPException

from app.api.v1.dependencies import get_semantic_search_service
from app.models.vector_store import SemanticSearchRequest, SemanticSearchResponse
from app.services.embeddings import EmbeddingError
from app.services.vector_store import SemanticSearchService, VectorStoreError

router = APIRouter(tags=["search"])


@router.post(
    "/search",
    response_model=SemanticSearchResponse,
    summary="Semantic similarity search across indexed research passages",
)
async def semantic_search(
    request: SemanticSearchRequest,
    search_service: SemanticSearchService = Depends(get_semantic_search_service),
) -> SemanticSearchResponse:
    """Embed a natural-language query and retrieve top-k matching passages from Qdrant."""
    try:
        return await search_service.search(
            query=request.query,
            top_k=request.top_k,
            document_id=request.document_id,
        )
    except (VectorStoreError, EmbeddingError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
