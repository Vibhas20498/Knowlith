"""End-to-end hybrid retrieval orchestrator combining dense, BM25, RRF, reranking, and context assembly."""

import time

from starlette.concurrency import run_in_threadpool

from app.models.retrieval import (
    RetrievalFilters,
    RetrievalSearchRequest,
    RetrievalSearchResponse,
)
from app.services.retrieval.bm25_store import BM25LexicalStore
from app.services.retrieval.context_assembler import ContextAssembler
from app.services.retrieval.dense import DenseRetriever
from app.services.retrieval.exceptions import RetrievalValidationError
from app.services.retrieval.fusion import FusedCandidate, reciprocal_rank_fusion
from app.services.retrieval.reranker import CrossEncoderReranker


class HybridRetriever:
    """Orchestrates query validation, dense/BM25 retrieval, RRF, reranking, and context assembly."""

    def __init__(
        self,
        dense_retriever: DenseRetriever,
        lexical_store: BM25LexicalStore,
        reranker: CrossEncoderReranker,
        context_assembler: ContextAssembler | None = None,
        rrf_k: int = 60,
        default_reranker_top_k: int = 10,
    ) -> None:
        self.dense_retriever = dense_retriever
        self.lexical_store = lexical_store
        self.reranker = reranker
        self.context_assembler = context_assembler or ContextAssembler()
        self.rrf_k = rrf_k
        self.default_reranker_top_k = default_reranker_top_k

    def search_sync(
        self,
        request: RetrievalSearchRequest,
        mode_override: str | None = None,
    ) -> RetrievalSearchResponse:
        """Execute synchronous retrieval pipeline across dense, BM25, RRF, and optional reranking."""
        start_time = time.perf_counter()

        cleaned_query = (request.query or "").strip()
        if not cleaned_query:
            raise RetrievalValidationError("Search query cannot be empty or whitespace.")

        if (
            request.start_page is not None
            and request.end_page is not None
            and request.start_page > request.end_page
        ):
            raise RetrievalValidationError(
                "start_page cannot be greater than end_page."
            )

        filters = RetrievalFilters(
            document_id=request.document_id,
            filename=request.filename,
            section=request.section,
            start_page=request.start_page,
            end_page=request.end_page,
        )

        mode = mode_override or ("hybrid" if request.enable_hybrid else "dense")
        if mode not in {"hybrid", "dense", "bm25"}:
            raise RetrievalValidationError(f"Unsupported retrieval mode '{mode}'.")

        candidate_limit = max(request.candidate_k, request.top_k)

        dense_candidates = []
        bm25_candidates = []

        if mode in {"hybrid", "dense"}:
            dense_candidates = self.dense_retriever.retrieve(
                query=cleaned_query,
                top_k=candidate_limit,
                filters=filters,
            )

        if mode in {"hybrid", "bm25"}:
            bm25_candidates = self.lexical_store.search(
                query=cleaned_query,
                top_k=candidate_limit,
                filters=filters,
            )

        if mode == "hybrid":
            fused = reciprocal_rank_fusion(
                dense_candidates=dense_candidates,
                bm25_candidates=bm25_candidates,
                rrf_k=self.rrf_k,
            )
        elif mode == "dense":
            fused = [
                FusedCandidate(
                    chunk_id=c.chunk_id,
                    document_id=c.document_id,
                    filename=c.filename,
                    chunk_index=c.chunk_index,
                    text=c.text,
                    token_count=c.token_count,
                    start_page=c.start_page,
                    end_page=c.end_page,
                    source_pages=list(c.source_pages),
                    section=c.section,
                    dense_rank=c.dense_rank,
                    dense_score=c.dense_score,
                    bm25_rank=None,
                    bm25_score=None,
                    rrf_score=round(1.0 / (self.rrf_k + c.dense_rank), 8),
                    retrieval_sources=["dense"],
                )
                for c in dense_candidates
            ]
        else:
            fused = [
                FusedCandidate(
                    chunk_id=c.chunk_id,
                    document_id=c.document_id,
                    filename=c.filename,
                    chunk_index=c.chunk_index,
                    text=c.text,
                    token_count=c.token_count,
                    start_page=c.start_page,
                    end_page=c.end_page,
                    source_pages=list(c.source_pages),
                    section=c.section,
                    dense_rank=None,
                    dense_score=None,
                    bm25_rank=c.bm25_rank,
                    bm25_score=c.bm25_score,
                    rrf_score=round(1.0 / (self.rrf_k + c.bm25_rank), 8),
                    retrieval_sources=["bm25"],
                )
                for c in bm25_candidates
            ]

        fused_count = len(fused)

        reranked = fused
        if request.enable_reranking and fused:
            rerank_k = max(request.top_k, self.default_reranker_top_k)
            reranked = self.reranker.rerank(
                query=cleaned_query,
                candidates=fused,
                rerank_top_k=rerank_k,
            )

        assembled = self.context_assembler.assemble(
            candidates=reranked,
            top_k=request.top_k,
            max_context_tokens=request.max_context_tokens,
        )

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        mode_label = (
            f"{mode}+rerank" if request.enable_reranking and fused_count > 0 else mode
        )

        if not assembled.passages:
            msg = "No matching passages found for the given query and filters."
        else:
            msg = (
                f"Retrieved {len(assembled.passages)} passage(s) using {mode_label} "
                f"(dense={len(dense_candidates)}, bm25={len(bm25_candidates)}, fused={fused_count})."
            )

        return RetrievalSearchResponse(
            query=cleaned_query,
            retrieval_mode=mode_label,
            total_results=len(assembled.passages),
            dense_candidates_count=len(dense_candidates),
            bm25_candidates_count=len(bm25_candidates),
            fused_results_count=fused_count,
            reranking_enabled=request.enable_reranking,
            context_tokens_used=assembled.total_tokens,
            processing_time_ms=elapsed_ms,
            results=assembled.passages,
            message=msg,
        )

    async def search(
        self,
        request: RetrievalSearchRequest,
        mode_override: str | None = None,
    ) -> RetrievalSearchResponse:
        """Execute hybrid retrieval inside FastAPI's worker threadpool."""
        return await run_in_threadpool(self.search_sync, request, mode_override)
