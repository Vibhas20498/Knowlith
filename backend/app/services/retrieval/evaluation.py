"""Reproducible retrieval evaluation metrics (Precision@K, Recall@K, MRR, nDCG@K)."""

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EvaluationQuery:
    """Single benchmark query paired with explicit ground-truth relevant chunk IDs."""

    query_id: str
    query: str
    relevant_chunk_ids: frozenset[str]


@dataclass(frozen=True)
class RetrievalMethodReport:
    """Aggregated IR metrics across an evaluation query set."""

    method: str
    k: int
    query_count: int
    precision_at_k: float
    recall_at_k: float
    mrr: float
    ndcg_at_k: float


def compute_precision_at_k(retrieved_ids: list[str], relevant_ids: set[str] | frozenset[str], k: int) -> float:
    """Fraction of top-k retrieved chunks that are relevant."""
    if k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    if not top:
        return 0.0
    hits = sum(1 for cid in top if cid in relevant_ids)
    return hits / len(top)


def compute_recall_at_k(retrieved_ids: list[str], relevant_ids: set[str] | frozenset[str], k: int) -> float:
    """Fraction of all ground-truth relevant chunks appearing in the top-k results."""
    if not relevant_ids or k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    hits = sum(1 for cid in top if cid in relevant_ids)
    return hits / len(relevant_ids)


def compute_reciprocal_rank(retrieved_ids: list[str], relevant_ids: set[str] | frozenset[str]) -> float:
    """Reciprocal rank (1 / rank) of the first relevant chunk, or 0.0 if absent."""
    for rank, cid in enumerate(retrieved_ids, start=1):
        if cid in relevant_ids:
            return 1.0 / rank
    return 0.0


def compute_ndcg_at_k(retrieved_ids: list[str], relevant_ids: set[str] | frozenset[str], k: int) -> float:
    """Binary-relevance Normalized Discounted Cumulative Gain at cutoff k."""
    if not relevant_ids or k <= 0:
        return 0.0
    top = retrieved_ids[:k]
    dcg = 0.0
    for idx, cid in enumerate(top, start=1):
        if cid in relevant_ids:
            dcg += 1.0 / math.log2(idx + 1)

    ideal_hits = min(len(relevant_ids), k)
    idcg = sum(1.0 / math.log2(idx + 1) for idx in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0.0 else 0.0


def evaluate_retriever(
    method_name: str,
    queries: list[EvaluationQuery],
    retrieve_fn,
    k: int = 3,
) -> RetrievalMethodReport:
    """Run retrieve_fn(query_text, k) across all EvaluationQuery items and average metrics."""
    if not queries:
        return RetrievalMethodReport(
            method=method_name,
            k=k,
            query_count=0,
            precision_at_k=0.0,
            recall_at_k=0.0,
            mrr=0.0,
            ndcg_at_k=0.0,
        )

    p_scores: list[float] = []
    r_scores: list[float] = []
    rr_scores: list[float] = []
    ndcg_scores: list[float] = []

    for item in queries:
        retrieved_ids = list(retrieve_fn(item.query, k))
        p_scores.append(compute_precision_at_k(retrieved_ids, item.relevant_chunk_ids, k))
        r_scores.append(compute_recall_at_k(retrieved_ids, item.relevant_chunk_ids, k))
        rr_scores.append(compute_reciprocal_rank(retrieved_ids, item.relevant_chunk_ids))
        ndcg_scores.append(compute_ndcg_at_k(retrieved_ids, item.relevant_chunk_ids, k))

    n = len(queries)
    return RetrievalMethodReport(
        method=method_name,
        k=k,
        query_count=n,
        precision_at_k=round(sum(p_scores) / n, 4),
        recall_at_k=round(sum(r_scores) / n, 4),
        mrr=round(sum(rr_scores) / n, 4),
        ndcg_at_k=round(sum(ndcg_scores) / n, 4),
    )
