"""Advanced hybrid retrieval, status, and index reconciliation endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from starlette.concurrency import run_in_threadpool

from app.api.v1.dependencies import (
    get_bm25_lexical_store,
    get_cross_encoder_reranker,
    get_dual_index_synchronizer,
    get_hybrid_retriever,
    get_qdrant_collection_manager,
)
from app.core.config import Settings, get_settings
from app.models.retrieval import (
    IndexReconcileResponse,
    RetrievalSearchRequest,
    RetrievalSearchResponse,
    RetrievalStatusResponse,
)
from app.services.embeddings import EmbeddingError
from app.services.retrieval import (
    BM25LexicalStore,
    CrossEncoderReranker,
    DualIndexSynchronizer,
    HybridRetriever,
    RetrievalError,
)
from app.services.vector_store import QdrantCollectionManager, VectorStoreError

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


@router.post(
    "/search",
    response_model=RetrievalSearchResponse,
    summary="Hybrid dense + BM25 RRF retrieval with optional cross-encoder reranking",
)
async def advanced_retrieval_search(
    request: RetrievalSearchRequest,
    retriever: HybridRetriever = Depends(get_hybrid_retriever),
) -> RetrievalSearchResponse:
    """Execute hybrid retrieval, RRF fusion, optional reranking, and context assembly."""
    try:
        return await retriever.search(request)
    except (RetrievalError, VectorStoreError, EmbeddingError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get(
    "/status",
    response_model=RetrievalStatusResponse,
    summary="Inspect dense Qdrant, BM25 SQLite FTS5, and reranker status",
)
async def retrieval_status(
    settings: Settings = Depends(get_settings),
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
    lexical_store: BM25LexicalStore = Depends(get_bm25_lexical_store),
    reranker: CrossEncoderReranker = Depends(get_cross_encoder_reranker),
) -> RetrievalStatusResponse:
    """Return live availability and counts across all retrieval subsystems."""
    qdrant_status = await run_in_threadpool(collection_manager.get_status)
    bm25_ok = await run_in_threadpool(lexical_store.is_available)
    lexical_count = (
        await run_in_threadpool(lexical_store.count_chunks) if bm25_ok else 0
    )

    in_sync = (
        qdrant_status.connected
        and bm25_ok
        and qdrant_status.total_points == lexical_count
    )

    if not qdrant_status.connected and not bm25_ok:
        msg = "Both Qdrant dense store and SQLite FTS5 lexical store are unavailable."
    elif not in_sync:
        msg = (
            f"Index mismatch detected: Qdrant has {qdrant_status.total_points} point(s) "
            f"while BM25 lexical store has {lexical_count} chunk(s). Run reconcile to repair."
        )
    else:
        msg = (
            f"Hybrid retrieval ready ({qdrant_status.total_points} synchronized passage(s) "
            "in Qdrant and SQLite FTS5)."
        )

    return RetrievalStatusResponse(
        dense_available=qdrant_status.connected,
        bm25_available=bm25_ok,
        indexed_lexical_chunks=lexical_count,
        qdrant_collection_name=qdrant_status.collection_name,
        qdrant_mode=qdrant_status.mode,
        qdrant_collection_exists=qdrant_status.collection_exists,
        qdrant_total_points=qdrant_status.total_points,
        qdrant_vector_dimension=qdrant_status.vector_dimension,
        qdrant_distance_metric=qdrant_status.distance_metric,
        indexes_in_sync=in_sync,
        reranker_enabled_by_default=settings.reranker_enabled,
        reranker_loaded=reranker.is_loaded,
        reranker_model_name=reranker.model_name,
        reranker_top_k=settings.reranker_top_k,
        rrf_k=settings.rrf_k,
        default_candidate_k=settings.default_retrieval_candidate_k,
        default_max_context_tokens=settings.default_max_context_tokens,
        message=msg,
    )


@router.post(
    "/reconcile",
    response_model=IndexReconcileResponse,
    summary="Rebuild/reconcile SQLite FTS5 lexical index from Qdrant payloads",
)
async def reconcile_indexes(
    synchronizer: DualIndexSynchronizer = Depends(get_dual_index_synchronizer),
) -> IndexReconcileResponse:
    """Repair inconsistencies between Qdrant and SQLite FTS5 using Qdrant as source of truth."""
    try:
        return await synchronizer.reconcile_from_qdrant()
    except (RetrievalError, VectorStoreError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
