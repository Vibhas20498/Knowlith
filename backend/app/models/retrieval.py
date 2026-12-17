"""Pydantic schemas for hybrid retrieval, filtering, reranking, status, and reconciliation."""

from pydantic import BaseModel, Field


class RetrievalFilters(BaseModel):
    """Normalized metadata filters shared across dense and BM25 retrieval."""

    document_id: str | None = None
    filename: str | None = None
    section: str | None = None
    start_page: int | None = Field(default=None, ge=1)
    end_page: int | None = Field(default=None, ge=1)


class RetrievalSearchRequest(BaseModel):
    """Request payload for POST /api/v1/retrieval/search."""

    query: str = Field(..., min_length=1, description="Natural-language research query.")
    top_k: int = Field(default=5, ge=1, le=50)
    candidate_k: int = Field(default=20, ge=1, le=100)
    document_id: str | None = None
    filename: str | None = None
    section: str | None = None
    start_page: int | None = Field(default=None, ge=1)
    end_page: int | None = Field(default=None, ge=1)
    enable_reranking: bool = False
    enable_hybrid: bool = True
    max_context_tokens: int | None = Field(default=None, ge=50, le=32000)


class RetrievedPassage(BaseModel):
    """Ranked research passage with provenance and per-stage retrieval metrics."""

    chunk_id: str
    document_id: str
    filename: str
    text: str
    token_count: int = Field(..., ge=1)
    section: str | None = None
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)
    source_pages: list[int] = Field(..., min_length=1)
    dense_rank: int | None = Field(default=None, ge=1)
    dense_score: float | None = None
    bm25_rank: int | None = Field(default=None, ge=1)
    bm25_score: float | None = None
    rrf_score: float
    reranker_score: float | None = None
    final_rank: int = Field(..., ge=1)
    retrieval_sources: list[str] = Field(default_factory=list)


class RetrievalSearchResponse(BaseModel):
    """Response payload returned by POST /api/v1/retrieval/search."""

    query: str
    retrieval_mode: str
    total_results: int = Field(..., ge=0)
    dense_candidates_count: int = Field(..., ge=0)
    bm25_candidates_count: int = Field(..., ge=0)
    fused_results_count: int = Field(..., ge=0)
    reranking_enabled: bool
    context_tokens_used: int = Field(..., ge=0)
    processing_time_ms: float = Field(..., ge=0.0)
    results: list[RetrievedPassage]
    message: str


class RetrievalStatusResponse(BaseModel):
    """Status snapshot of dense Qdrant, BM25 SQLite FTS5, and optional reranker."""

    dense_available: bool
    bm25_available: bool
    indexed_lexical_chunks: int = Field(..., ge=0)
    qdrant_collection_name: str
    qdrant_mode: str
    qdrant_collection_exists: bool
    qdrant_total_points: int = Field(..., ge=0)
    qdrant_vector_dimension: int = Field(..., gt=0)
    qdrant_distance_metric: str
    indexes_in_sync: bool
    reranker_enabled_by_default: bool
    reranker_loaded: bool
    reranker_model_name: str
    reranker_top_k: int = Field(..., gt=0)
    rrf_k: int = Field(..., gt=0)
    default_candidate_k: int = Field(..., gt=0)
    default_max_context_tokens: int = Field(..., gt=0)
    message: str


class IndexReconcileResponse(BaseModel):
    """Report returned after reconciling SQLite FTS5 lexical index against Qdrant."""

    qdrant_points: int = Field(..., ge=0)
    lexical_chunks_before: int = Field(..., ge=0)
    lexical_chunks_after: int = Field(..., ge=0)
    added_or_updated: int = Field(..., ge=0)
    removed_orphans: int = Field(..., ge=0)
    in_sync: bool
    message: str
