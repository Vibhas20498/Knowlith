"""Reciprocal Rank Fusion (RRF) for merging dense and BM25 candidates."""

from dataclasses import dataclass

from app.services.retrieval.bm25_store import LexicalCandidate
from app.services.retrieval.dense import DenseCandidate
from app.services.retrieval.exceptions import RetrievalValidationError


@dataclass
class FusedCandidate:
    """Merged retrieval candidate preserving per-retriever ranks and RRF score."""

    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    text: str
    token_count: int
    start_page: int
    end_page: int
    source_pages: list[int]
    section: str | None
    dense_rank: int | None
    dense_score: float | None
    bm25_rank: int | None
    bm25_score: float | None
    rrf_score: float
    retrieval_sources: list[str]
    reranker_score: float | None = None


def reciprocal_rank_fusion(
    dense_candidates: list[DenseCandidate],
    bm25_candidates: list[LexicalCandidate],
    rrf_k: int = 60,
) -> list[FusedCandidate]:
    """Combine dense and BM25 ranked lists using RRF_score(d) = sum(1 / (k + rank_i(d)))."""
    if rrf_k <= 0:
        raise RetrievalValidationError("rrf_k must be greater than 0.")

    merged: dict[str, FusedCandidate] = {}

    for item in dense_candidates:
        contrib = 1.0 / (rrf_k + item.dense_rank)
        merged[item.chunk_id] = FusedCandidate(
            chunk_id=item.chunk_id,
            document_id=item.document_id,
            filename=item.filename,
            chunk_index=item.chunk_index,
            text=item.text,
            token_count=item.token_count,
            start_page=item.start_page,
            end_page=item.end_page,
            source_pages=list(item.source_pages),
            section=item.section,
            dense_rank=item.dense_rank,
            dense_score=item.dense_score,
            bm25_rank=None,
            bm25_score=None,
            rrf_score=contrib,
            retrieval_sources=["dense"],
        )

    for item in bm25_candidates:
        contrib = 1.0 / (rrf_k + item.bm25_rank)
        existing = merged.get(item.chunk_id)
        if existing is None:
            merged[item.chunk_id] = FusedCandidate(
                chunk_id=item.chunk_id,
                document_id=item.document_id,
                filename=item.filename,
                chunk_index=item.chunk_index,
                text=item.text,
                token_count=item.token_count,
                start_page=item.start_page,
                end_page=item.end_page,
                source_pages=list(item.source_pages),
                section=item.section,
                dense_rank=None,
                dense_score=None,
                bm25_rank=item.bm25_rank,
                bm25_score=item.bm25_score,
                rrf_score=contrib,
                retrieval_sources=["bm25"],
            )
        else:
            existing.bm25_rank = item.bm25_rank
            existing.bm25_score = item.bm25_score
            existing.rrf_score += contrib
            if "bm25" not in existing.retrieval_sources:
                existing.retrieval_sources.append("bm25")

    fused = list(merged.values())
    for cand in fused:
        cand.rrf_score = round(cand.rrf_score, 8)

    fused.sort(
        key=lambda c: (
            -c.rrf_score,
            -(c.dense_score if c.dense_score is not None else -1.0),
            -(c.bm25_score if c.bm25_score is not None else -1.0),
            c.chunk_index,
        )
    )
    return fused
