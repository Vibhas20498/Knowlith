"""Reproducible retrieval evaluation benchmark comparing Dense-only, BM25-only, Hybrid RRF, and Reranked retrieval.

Relevance labeling methodology:
- Fixed synthetic academic corpus of 8 chunks across 3 papers with domain-distinct
  semantic passages AND exact identifier/acronym passages (e.g., 'PyMuPDF fitz.open',
  'BM25-Okapi', 'BAAI/bge-small-en-v1.5', 'Reciprocal Rank Fusion k=60').
- Each EvaluationQuery defines explicit binary ground-truth `relevant_chunk_ids`
  corresponding to the chunk(s) directly answering that query.
- Metrics computed at cutoff k=3: Precision@3, Recall@3, MRR, and binary nDCG@3.
"""

from datetime import datetime, timezone
import math

import pytest

from app.models.embedding import EmbeddedChunk
from app.models.retrieval import RetrievalSearchRequest
from app.services.embeddings import EmbeddingModelManager, EmbeddingService
from app.services.retrieval import (
    BM25LexicalStore,
    ContextAssembler,
    CrossEncoderReranker,
    DenseRetriever,
    EvaluationQuery,
    HybridRetriever,
    RetrievalMethodReport,
    compute_ndcg_at_k,
    compute_precision_at_k,
    compute_recall_at_k,
    compute_reciprocal_rank,
    evaluate_retriever,
)
from app.services.vector_store import QdrantClientManager, QdrantCollectionManager, VectorIndexer
from tests.test_vector_store import FakeQdrantClient


def _corpus_vector(text: str) -> list[float]:
    """Deterministic 384-d semantic subspace projection for evaluation fixtures."""
    lower = text.lower()
    vec = [0.01] * 384
    topics = [
        (("semantic", "conceptual", "meaning", "paraphrase", "cosine"), 0, 64),
        (("pdf", "extraction", "pymupdf", "metadata", "pages"), 64, 128),
        (("chunk", "overlap", "boundary", "window", "token"), 128, 192),
        (("fusion", "rank", "hybrid", "combine", "ensemble"), 192, 256),
        (("citation", "provenance", "page", "attribution", "source"), 256, 320),
        (("clinical", "trial", "biomarker", "patient", "cohort"), 320, 384),
    ]
    for keywords, start, end in topics:
        if any(kw in lower for kw in keywords):
            for idx in range(start, end):
                vec[idx] = 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec]


class BenchmarkEncoder:
    def get_embedding_dimension(self) -> int:
        return 384

    def encode(
        self,
        texts: list[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        return [_corpus_vector(t) for t in texts]


def build_evaluation_corpus() -> list[EmbeddedChunk]:
    """Deterministic 8-chunk synthetic research corpus separated from user documents."""
    specs = [
        ("c-pdf-1", "doc-a", "knowlith_arch.pdf", 1, "Methodology",
         "PDF text extraction relies on PyMuPDF fitz.open streaming page by page without OCR fabrication."),
        ("c-chunk-1", "doc-a", "knowlith_arch.pdf", 2, "Methodology",
         "Token-aware sliding window chunking applies 120 overlap tokens across paragraph boundaries."),
        ("c-emb-1", "doc-a", "knowlith_arch.pdf", 3, "Methodology",
         "Normalized embeddings from BAAI/bge-small-en-v1.5 support conceptual paraphrase matching via cosine similarity."),
        ("c-bm25-1", "doc-b", "lexical_ir.pdf", 1, "Introduction",
         "Exact technical identifiers such as SQLite FTS5 porter unicode61 and XQ-742 require lexical matching."),
        ("c-rrf-1", "doc-b", "lexical_ir.pdf", 2, "Methodology",
         "Reciprocal Rank Fusion combines heterogeneous rank lists with parameter RRF_K=60 without score calibration."),
        ("c-cite-1", "doc-b", "lexical_ir.pdf", 3, "Results",
         "Strict provenance attribution retains start_page, end_page, and source_pages for every synthesized answer."),
        ("c-bio-1", "doc-c", "clinical_ml.pdf", 1, "Results",
         "Biomarker screening across the oncology patient cohort improved early triage sensitivity."),
        ("c-bio-2", "doc-c", "clinical_ml.pdf", 2, "Discussion",
         "Longitudinal clinical trial follow-up highlights cohort attrition bias in outpatient clinics."),
    ]
    return [
        EmbeddedChunk(
            chunk_id=cid,
            document_id=did,
            filename=fname,
            chunk_index=idx,
            text=text,
            token_count=len(text.split()),
            start_page=page,
            end_page=page,
            source_pages=[page],
            section=sec,
            embedding_model="BAAI/bge-small-en-v1.5",
            embedding_dimension=384,
            vector=_corpus_vector(text),
            created_at=datetime.now(timezone.utc),
        )
        for idx, (cid, did, fname, page, sec, text) in enumerate(specs)
    ]


EVALUATION_QUERIES: list[EvaluationQuery] = [
    EvaluationQuery("q1", "conceptual meaning matching with cosine paraphrase", frozenset({"c-emb-1"})),
    EvaluationQuery("q2", "XQ-742 unicode61 SQLite FTS5 exact identifier", frozenset({"c-bm25-1"})),
    EvaluationQuery("q3", "fitz.open page extraction PDF", frozenset({"c-pdf-1"})),
    EvaluationQuery("q4", "combine rank ensemble RRF_K=60", frozenset({"c-rrf-1"})),
    EvaluationQuery("q5", "source attribution page provenance retention", frozenset({"c-cite-1"})),
    EvaluationQuery("q6", "oncology biomarker clinical triage sensitivity", frozenset({"c-bio-1"})),
]


def run_benchmark_comparison(tmp_path) -> list[RetrievalMethodReport]:
    """Run all 4 retrieval modes on the evaluation corpus and return measured reports."""
    fake_client = FakeQdrantClient()
    client_mgr = QdrantClientManager(mode="local", local_path=str(tmp_path / "eval_qdrant"))
    client_mgr._client = fake_client
    collection_mgr = QdrantCollectionManager(client_mgr, "knowlith_research", 384)
    indexer = VectorIndexer(collection_mgr, "BAAI/bge-small-en-v1.5", 384)
    bm25_store = BM25LexicalStore(tmp_path / "eval_lex.db")

    emb_mgr = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=lambda *_: BenchmarkEncoder(),
    )
    emb_service = EmbeddingService(emb_mgr)

    corpus = build_evaluation_corpus()
    indexer.index_chunks_sync("doc-a", [c for c in corpus if c.document_id == "doc-a"])
    indexer.index_chunks_sync("doc-b", [c for c in corpus if c.document_id == "doc-b"])
    indexer.index_chunks_sync("doc-c", [c for c in corpus if c.document_id == "doc-c"])
    bm25_store.upsert_chunks(corpus)

    # Term-overlap cross-encoder mock representing cross-attention interaction scoring
    class LexicalInteractionCrossEncoder:
        def predict(self, pairs, **kwargs):
            scores = []
            for query, passage in pairs:
                q_terms = {w.strip(".,()") for w in query.lower().split()}
                p_terms = {w.strip(".,()") for w in passage.lower().split()}
                overlap = len(q_terms & p_terms)
                scores.append(float(overlap) + 0.05)
            return scores

    reranker = CrossEncoderReranker(model_loader=lambda *_: LexicalInteractionCrossEncoder())
    retriever = HybridRetriever(
        dense_retriever=DenseRetriever(collection_mgr, emb_service),
        lexical_store=bm25_store,
        reranker=reranker,
        context_assembler=ContextAssembler(),
    )

    try:
        reports = [
            evaluate_retriever(
                "dense_only",
                EVALUATION_QUERIES,
                lambda q, k: [
                    p.chunk_id
                    for p in retriever.search_sync(
                        RetrievalSearchRequest(query=q, top_k=k, enable_hybrid=False)
                    ).results
                ],
                k=3,
            ),
            evaluate_retriever(
                "bm25_only",
                EVALUATION_QUERIES,
                lambda q, k: [
                    p.chunk_id
                    for p in retriever.search_sync(
                        RetrievalSearchRequest(query=q, top_k=k), mode_override="bm25"
                    ).results
                ],
                k=3,
            ),
            evaluate_retriever(
                "hybrid_rrf",
                EVALUATION_QUERIES,
                lambda q, k: [
                    p.chunk_id
                    for p in retriever.search_sync(
                        RetrievalSearchRequest(query=q, top_k=k, enable_hybrid=True, enable_reranking=False)
                    ).results
                ],
                k=3,
            ),
            evaluate_retriever(
                "hybrid_rrf_rerank_mocked",
                EVALUATION_QUERIES,
                lambda q, k: [
                    p.chunk_id
                    for p in retriever.search_sync(
                        RetrievalSearchRequest(query=q, top_k=k, enable_hybrid=True, enable_reranking=True)
                    ).results
                ],
                k=3,
            ),
        ]
        return reports
    finally:
        bm25_store.close()


def test_ir_metric_primitives() -> None:
    rel = frozenset({"a", "c"})
    ranked = ["a", "b", "c", "d"]
    assert compute_precision_at_k(ranked, rel, 3) == pytest.approx(2 / 3)
    assert compute_recall_at_k(ranked, rel, 3) == pytest.approx(1.0)
    assert compute_reciprocal_rank(["b", "c", "a"], rel) == pytest.approx(0.5)
    assert compute_ndcg_at_k(["a", "c", "b"], rel, 3) == pytest.approx(1.0)


def test_retrieval_evaluation_benchmark(tmp_path) -> None:
    reports = run_benchmark_comparison(tmp_path)
    by_method = {r.method: r for r in reports}

    assert by_method["dense_only"].query_count == len(EVALUATION_QUERIES)
    assert by_method["bm25_only"].query_count == len(EVALUATION_QUERIES)
    assert by_method["hybrid_rrf"].query_count == len(EVALUATION_QUERIES)
    assert by_method["hybrid_rrf_rerank_mocked"].query_count == len(EVALUATION_QUERIES)

    # Measured hybrid recall & MRR on this mixed semantic+identifier benchmark >= single-mode baselines
    assert by_method["hybrid_rrf"].recall_at_k >= by_method["dense_only"].recall_at_k
    assert by_method["hybrid_rrf"].mrr >= by_method["dense_only"].mrr
    assert by_method["hybrid_rrf"].mrr > 0.7
