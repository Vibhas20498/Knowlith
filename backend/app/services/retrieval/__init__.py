"""Modular hybrid retrieval engine: dense Qdrant, SQLite FTS5 BM25, RRF, reranker, and context assembly."""

from app.services.retrieval.bm25_store import (
    BM25LexicalStore,
    LexicalCandidate,
    build_safe_fts5_match_query,
)
from app.services.retrieval.context_assembler import AssembledContext, ContextAssembler
from app.services.retrieval.dense import DenseCandidate, DenseRetriever
from app.services.retrieval.evaluation import (
    EvaluationQuery,
    RetrievalMethodReport,
    compute_ndcg_at_k,
    compute_precision_at_k,
    compute_recall_at_k,
    compute_reciprocal_rank,
    evaluate_retriever,
)
from app.services.retrieval.exceptions import (
    IndexSyncError,
    LexicalStoreError,
    RerankerError,
    RetrievalError,
    RetrievalValidationError,
)
from app.services.retrieval.fusion import FusedCandidate, reciprocal_rank_fusion
from app.services.retrieval.pipeline import HybridRetriever
from app.services.retrieval.reranker import CrossEncoderReranker
from app.services.retrieval.sync import DualIndexSynchronizer

__all__ = [
    "AssembledContext",
    "BM25LexicalStore",
    "ContextAssembler",
    "CrossEncoderReranker",
    "DenseCandidate",
    "DenseRetriever",
    "DualIndexSynchronizer",
    "EvaluationQuery",
    "FusedCandidate",
    "HybridRetriever",
    "IndexSyncError",
    "LexicalCandidate",
    "LexicalStoreError",
    "RerankerError",
    "RetrievalError",
    "RetrievalMethodReport",
    "RetrievalValidationError",
    "build_safe_fts5_match_query",
    "compute_ndcg_at_k",
    "compute_precision_at_k",
    "compute_recall_at_k",
    "compute_reciprocal_rank",
    "evaluate_retriever",
    "reciprocal_rank_fusion",
]
