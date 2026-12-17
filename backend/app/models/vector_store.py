"""Pydantic schemas for Qdrant vector indexing, semantic search, deletion, and status."""

from pydantic import BaseModel, Field


class IndexDocumentResponse(BaseModel):
    """Structured response returned after indexing a document's vectors in Qdrant."""

    document_id: str
    collection_name: str
    embedding_model: str
    embedding_dimension: int = Field(..., gt=0)
    total_chunks: int = Field(..., ge=0)
    indexed_chunks: int = Field(..., ge=0)
    failed_chunks: int = Field(..., ge=0)
    processing_time_ms: float = Field(..., ge=0.0)
    status: str
    message: str


class SemanticSearchRequest(BaseModel):
    """Query payload for semantic similarity search across indexed chunks."""

    query: str = Field(..., min_length=1, description="Natural-language search query.")
    top_k: int = Field(default=5, ge=1, le=50)
    document_id: str | None = Field(
        default=None,
        description="Optional document_id to scope results to a single paper.",
    )


class SearchResultItem(BaseModel):
    """Single ranked passage returned by semantic similarity search."""

    chunk_id: str
    document_id: str
    filename: str
    text: str
    score: float
    section: str | None = None
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)
    source_pages: list[int] = Field(..., min_length=1)


class SemanticSearchResponse(BaseModel):
    """Response returned by POST /api/v1/search."""

    query: str
    top_k: int = Field(..., ge=1)
    document_id_filter: str | None = None
    collection_name: str
    embedding_model: str
    total_results: int = Field(..., ge=0)
    processing_time_ms: float = Field(..., ge=0.0)
    results: list[SearchResultItem]
    message: str


class DeleteDocumentVectorsResponse(BaseModel):
    """Response returned after removing all Qdrant vectors for a document."""

    document_id: str
    collection_name: str
    deleted_count: int = Field(..., ge=0)
    status: str
    message: str


class VectorStoreStatusResponse(BaseModel):
    """Connection and collection summary for the Qdrant vector database."""

    connected: bool
    mode: str
    collection_name: str
    collection_exists: bool
    vector_dimension: int = Field(..., gt=0)
    distance_metric: str
    total_points: int = Field(..., ge=0)
    message: str
