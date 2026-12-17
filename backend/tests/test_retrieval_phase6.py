"""Comprehensive Phase 6 tests for Hybrid Retrieval (Dense + BM25 + RRF + Reranker + Context + Sync)."""

from datetime import datetime, timezone
import math
import os
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest
from qdrant_client.models import Distance

from app.api.v1.dependencies import (
    get_bm25_lexical_store,
    get_cross_encoder_reranker,
    get_document_store,
    get_embedding_model_manager,
    get_qdrant_client_manager,
)
from app.main import app
from app.models.document import (
    DocumentExtractionResponse,
    DocumentMetadata,
    ExtractedPage,
    ExtractionStatus,
)
from app.models.embedding import EmbeddedChunk
from app.models.retrieval import RetrievalFilters, RetrievalSearchRequest
from app.services.document_store import TemporaryDocumentStore
from app.services.embeddings import EmbeddingModelManager, EmbeddingService
from app.services.retrieval import (
    BM25LexicalStore,
    ContextAssembler,
    CrossEncoderReranker,
    DenseRetriever,
    DualIndexSynchronizer,
    HybridRetriever,
    IndexSyncError,
    RerankerError,
    RetrievalValidationError,
    build_safe_fts5_match_query,
    reciprocal_rank_fusion,
)
from app.services.vector_store import (
    DocumentVectorDeleter,
    QdrantClientManager,
    QdrantCollectionManager,
    VectorIndexer,
)
from tests.test_vector_store import FakeQdrantClient


def _unit_topic_vector(text: str) -> list[float]:
    """Deterministic 384-d unit vector encoding simple domain topics."""
    lower = text.lower()
    vec = [0.01] * 384
    if any(w in lower for w in ("semantic", "dense", "embedding", "vector", "bge")):
        for i in range(0, 96):
            vec[i] = 1.0
    if any(w in lower for w in ("bm25", "lexical", "keyword", "fts5", "sqlite")):
        for i in range(96, 192):
            vec[i] = 1.0
    if any(w in lower for w in ("citation", "page", "provenance", "chunk")):
        for i in range(192, 288):
            vec[i] = 1.0
    if any(w in lower for w in ("climate", "ocean", "glacier")):
        for i in range(288, 384):
            vec[i] = 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec]


class FakeTopicEncoder:
    def get_embedding_dimension(self) -> int:
        return 384

    def encode(
        self,
        texts: list[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        return [_unit_topic_vector(t) for t in texts]


def _make_embedded_chunk(
    chunk_id: str,
    document_id: str = "doc-1",
    filename: str = "research_paper.pdf",
    chunk_index: int = 0,
    text: str = "Semantic dense embeddings capture conceptual similarity.",
    start_page: int = 1,
    end_page: int = 1,
    section: str | None = "Introduction",
) -> EmbeddedChunk:
    return EmbeddedChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        filename=filename,
        chunk_index=chunk_index,
        text=text,
        token_count=max(1, len(text.split())),
        start_page=start_page,
        end_page=end_page,
        source_pages=list(range(start_page, end_page + 1)),
        section=section,
        embedding_model="BAAI/bge-small-en-v1.5",
        embedding_dimension=384,
        vector=_unit_topic_vector(text),
        created_at=datetime.now(timezone.utc),
    )


class HybridFakeQdrantClient(FakeQdrantClient):
    """Extends FakeQdrantClient with Qdrant Range filtering and scroll pagination."""

    def scroll(
        self,
        collection_name: str,
        limit: int = 256,
        offset=None,
        with_payload: bool = True,
        with_vectors: bool = False,
    ):
        bucket = list(self.points.get(collection_name, {}).values())
        start = 0 if offset is None else int(offset)
        page = bucket[start : start + limit]
        records = [
            SimpleNamespace(
                id=pt["id"],
                payload=pt["payload"] if with_payload else None,
            )
            for pt in page
        ]
        next_offset = start + limit if start + limit < len(bucket) else None
        return records, next_offset

    @staticmethod
    def _filter_points(items, q_filter):
        if q_filter is None:
            return list(items)
        must = getattr(q_filter, "must", None) or []
        result = []
        for item in items:
            ok = True
            for cond in must:
                val = item["payload"].get(cond.key)
                if getattr(cond, "match", None) is not None:
                    if val != cond.match.value:
                        ok = False
                        break
                elif getattr(cond, "range", None) is not None:
                    if val is None:
                        ok = False
                        break
                    r = cond.range
                    if r.gte is not None and not (val >= r.gte):
                        ok = False
                        break
                    if r.lte is not None and not (val <= r.lte):
                        ok = False
                        break
                    if r.gt is not None and not (val > r.gt):
                        ok = False
                        break
                    if r.lt is not None and not (val < r.lt):
                        ok = False
                        break
            if ok:
                result.append(item)
        return result


def _make_fake_qdrant_setup() -> tuple[
    HybridFakeQdrantClient, QdrantCollectionManager, VectorIndexer, DocumentVectorDeleter, EmbeddingService
]:
    fake_client = HybridFakeQdrantClient()
    client_mgr = QdrantClientManager(mode="local", local_path="./data/unused")
    client_mgr._client = fake_client
    collection_mgr = QdrantCollectionManager(
        client_manager=client_mgr,
        collection_name="knowlith_research",
        vector_dimension=384,
    )
    indexer = VectorIndexer(
        collection_manager=collection_mgr,
        expected_model_name="BAAI/bge-small-en-v1.5",
        expected_dimension=384,
    )
    deleter = DocumentVectorDeleter(collection_manager=collection_mgr)
    emb_mgr = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=lambda *_: FakeTopicEncoder(),
    )
    emb_service = EmbeddingService(model_manager=emb_mgr)
    return fake_client, collection_mgr, indexer, deleter, emb_service


def test_bm25_indexing_search_persistence_and_updates(tmp_path) -> None:
    db_file = tmp_path / "lexical.db"
    store = BM25LexicalStore(db_path=db_file)
    try:
        c1 = _make_embedded_chunk(
            chunk_id="c1",
            document_id="doc-1",
            filename="paper_a.pdf",
            chunk_index=0,
            text="SQLite FTS5 supports fast BM25 keyword retrieval locally.",
            start_page=1,
            end_page=2,
            section="Methodology",
        )
        c2 = _make_embedded_chunk(
            chunk_id="c2",
            document_id="doc-2",
            filename="paper_b.pdf",
            chunk_index=0,
            text="Glacier albedo decreases rapidly under Arctic warming.",
            start_page=4,
            end_page=5,
            section="Results",
        )
        store.upsert_chunks([c1, c2])
        assert store.count_chunks() == 2

        # Duplicate chunk_id upsert must replace, not duplicate
        store.upsert_chunks([c1])
        assert store.count_chunks() == 2

        # Search finds BM25 match with positive score
        hits = store.search("BM25 SQLite keyword", top_k=5)
        assert len(hits) == 1
        assert hits[0].chunk_id == "c1"
        assert hits[0].bm25_rank == 1
        assert hits[0].bm25_score > 0
        assert hits[0].source_pages == [1, 2]

        # Chunk update replaces text cleanly
        updated_c1 = _make_embedded_chunk(
            chunk_id="c1",
            document_id="doc-1",
            filename="paper_a.pdf",
            chunk_index=0,
            text="Reciprocal Rank Fusion merges heterogeneous rankings reliably.",
            start_page=1,
            end_page=2,
            section="Methodology",
        )
        store.upsert_chunks([updated_c1])
        assert store.count_chunks() == 2
        assert store.search("SQLite", top_k=5) == []
        updated_hits = store.search("Reciprocal Rank Fusion", top_k=5)
        assert [h.chunk_id for h in updated_hits] == ["c1"]
    finally:
        store.close()

    # Reopen from disk to confirm SQLite persistence across restarts
    reopened = BM25LexicalStore(db_path=db_file)
    try:
        assert reopened.count_chunks() == 2
        persisted = reopened.search("Reciprocal Rank Fusion", top_k=5)
        assert len(persisted) == 1
        assert persisted[0].filename == "paper_a.pdf"
        assert persisted[0].section == "Methodology"
    finally:
        reopened.close()


def test_safe_fts5_query_and_empty_punctuation_handling(tmp_path) -> None:
    assert build_safe_fts5_match_query("RRF: (k=60) + BM25?") == '"RRF" OR "k" OR "60" OR "BM25"'
    assert build_safe_fts5_match_query("??? --- !!! ...") is None

    store = BM25LexicalStore(db_path=tmp_path / "lex.db")
    try:
        store.upsert_chunks([_make_embedded_chunk("c1", text="Dense vector search.")])
        assert store.search("??? !!! ;;;", top_k=5) == []
        with pytest.raises(RetrievalValidationError):
            store.search("   ", top_k=5)
    finally:
        store.close()


def test_metadata_filters_consistent_across_dense_and_bm25(tmp_path) -> None:
    _, collection_mgr, indexer, _, emb_service = _make_fake_qdrant_setup()
    bm25_store = BM25LexicalStore(db_path=tmp_path / "filters.db")
    dense_retriever = DenseRetriever(collection_mgr, emb_service)

    chunks = [
        _make_embedded_chunk(
            "d1-p1", "doc-1", "alpha.pdf", 0,
            "Dense embeddings benchmark citation accuracy.", start_page=1, end_page=2, section="Introduction"
        ),
        _make_embedded_chunk(
            "d1-p5", "doc-1", "alpha.pdf", 1,
            "Dense embeddings benchmark ablation outcomes.", start_page=5, end_page=7, section="Results"
        ),
        _make_embedded_chunk(
            "d2-p5", "doc-2", "beta.pdf", 0,
            "Dense embeddings benchmark comparative study.", start_page=5, end_page=6, section="Results"
        ),
    ]
    indexer.index_chunks_sync("doc-1", chunks[:2])
    indexer.index_chunks_sync("doc-2", chunks[2:])
    bm25_store.upsert_chunks(chunks)

    try:
        # 1. Document filter
        doc_filter = RetrievalFilters(document_id="doc-2")
        assert [c.chunk_id for c in dense_retriever.retrieve("Dense embeddings", 5, doc_filter)] == ["d2-p5"]
        assert [c.chunk_id for c in bm25_store.search("Dense embeddings", 5, doc_filter)] == ["d2-p5"]

        # 2. Section filter (case-insensitive)
        sec_filter = RetrievalFilters(section="results")
        assert {c.chunk_id for c in dense_retriever.retrieve("Dense embeddings", 5, sec_filter)} == {"d1-p5", "d2-p5"}
        assert {c.chunk_id for c in bm25_store.search("Dense embeddings", 5, sec_filter)} == {"d1-p5", "d2-p5"}

        # 3. Overlapping page range filter: [2, 5] overlaps [1, 2], [5, 7], and [5, 6]
        page_overlap_all = RetrievalFilters(start_page=2, end_page=5)
        assert len(bm25_store.search("Dense embeddings", 5, page_overlap_all)) == 3
        assert len(dense_retriever.retrieve("Dense embeddings", 5, page_overlap_all)) == 3

        # Page range [3, 4] misses [1, 2] and [5, 7]
        page_miss = RetrievalFilters(start_page=3, end_page=4)
        assert bm25_store.search("Dense embeddings", 5, page_miss) == []
        assert dense_retriever.retrieve("Dense embeddings", 5, page_miss) == []

        # Filename filter
        file_filter = RetrievalFilters(filename="ALPHA.PDF")
        assert {c.chunk_id for c in bm25_store.search("Dense embeddings", 5, file_filter)} == {"d1-p1", "d1-p5"}
        assert {c.chunk_id for c in dense_retriever.retrieve("Dense embeddings", 5, file_filter)} == {"d1-p1", "d1-p5"}
    finally:
        bm25_store.close()


def test_rrf_score_single_source_and_combined_ranking() -> None:
    from app.services.retrieval.bm25_store import LexicalCandidate
    from app.services.retrieval.dense import DenseCandidate

    dense = [
        DenseCandidate("shared", "doc-1", "a.pdf", 0, "Shared passage", 5, 1, 1, [1], "Intro", 1, 0.91),
        DenseCandidate("dense-only", "doc-1", "a.pdf", 1, "Dense only passage", 5, 2, 2, [2], "Results", 2, 0.85),
    ]
    bm25 = [
        LexicalCandidate("bm25-only", "doc-1", "a.pdf", 2, "BM25 only passage", 5, 3, 3, [3], "Methods", 1, 4.2),
        LexicalCandidate("shared", "doc-1", "a.pdf", 0, "Shared passage", 5, 1, 1, [1], "Intro", 2, 3.8),
    ]

    fused = reciprocal_rank_fusion(dense, bm25, rrf_k=60)
    assert [c.chunk_id for c in fused] == ["shared", "bm25-only", "dense-only"]

    shared = fused[0]
    assert shared.dense_rank == 1
    assert shared.bm25_rank == 2
    assert shared.retrieval_sources == ["dense", "bm25"]
    expected_shared = round(1.0 / 61 + 1.0 / 62, 8)
    assert shared.rrf_score == expected_shared

    bm25_only = fused[1]
    assert bm25_only.dense_rank is None
    assert bm25_only.dense_score is None
    assert bm25_only.bm25_rank == 1
    assert bm25_only.retrieval_sources == ["bm25"]

    dense_only = fused[2]
    assert dense_only.bm25_rank is None
    assert dense_only.dense_rank == 2
    assert dense_only.retrieval_sources == ["dense"]


def test_context_assembler_dedup_overlap_token_limit_and_citations() -> None:
    from app.services.retrieval.fusion import FusedCandidate

    assembler = ContextAssembler(overlap_similarity_threshold=0.85)
    c1_text = " ".join(f"word{i}" for i in range(40))
    # Near-duplicate overlap (>=85% contained & <15 novel words) inside same document
    c2_overlap_text = " ".join(f"word{i}" for i in range(5, 42))
    c3_distinct_text = "Distinct empirical ablation on retrieval fusion precision and page provenance."

    candidates = [
        FusedCandidate("c1", "doc-1", "p.pdf", 0, c1_text, 40, 2, 3, [2, 3], "Methodology", 1, 0.9, 1, 3.0, 0.032, ["dense", "bm25"]),
        FusedCandidate("c1", "doc-1", "p.pdf", 0, c1_text, 40, 2, 3, [2, 3], "Methodology", 1, 0.9, 1, 3.0, 0.032, ["dense", "bm25"]),
        FusedCandidate("c2", "doc-1", "p.pdf", 1, c2_overlap_text, 37, 3, 3, [3], "Methodology", 2, 0.88, None, None, 0.016, ["dense"]),
        FusedCandidate("c3", "doc-1", "p.pdf", 2, c3_distinct_text, 10, 4, 4, [4], "Results", 3, 0.82, 2, 2.5, 0.031, ["dense", "bm25"]),
    ]

    # Without tight token cap -> c1 kept, duplicate c1 & overlapped c2 dropped, c3 kept
    assembled = assembler.assemble(candidates, top_k=5)
    assert [p.chunk_id for p in assembled.passages] == ["c1", "c3"]
    assert assembled.passages[0].final_rank == 1
    assert assembled.passages[0].source_pages == [2, 3]
    assert assembled.passages[1].final_rank == 2
    assert assembled.passages[1].section == "Results"

    # Tight token limit fits c1 only or c3 if c1 exceeds budget, never truncating text/citations
    capped = assembler.assemble(candidates, top_k=5, max_context_tokens=20)
    assert [p.chunk_id for p in capped.passages] == ["c3"]
    assert capped.passages[0].text == c3_distinct_text
    assert capped.passages[0].source_pages == [4]


def test_reranker_lazy_reuse_disabled_and_failure(tmp_path) -> None:
    load_count = 0

    class FakeCrossEncoder:
        def predict(self, pairs, **kwargs):
            # Reverse order preference: give higher score to second pair
            return [0.15 if i == 0 else 0.95 for i, _ in enumerate(pairs)]

    def fake_loader(name, device):
        nonlocal load_count
        load_count += 1
        return FakeCrossEncoder()

    _, collection_mgr, indexer, _, emb_service = _make_fake_qdrant_setup()
    bm25_store = BM25LexicalStore(db_path=tmp_path / "rr.db")
    chunks = [
        _make_embedded_chunk("c1", text="Dense vector search with Qdrant index.", start_page=1, end_page=1),
        _make_embedded_chunk("c2", text="BM25 lexical search using SQLite FTS5.", start_page=2, end_page=2),
    ]
    indexer.index_chunks_sync("doc-1", chunks)
    bm25_store.upsert_chunks(chunks)

    reranker = CrossEncoderReranker(model_loader=fake_loader, default_top_k=10)
    retriever = HybridRetriever(
        dense_retriever=DenseRetriever(collection_mgr, emb_service),
        lexical_store=bm25_store,
        reranker=reranker,
    )

    try:
        # 1. Disabled reranking never loads cross-encoder
        res_no_rr = retriever.search_sync(
            RetrievalSearchRequest(query="vector retrieval", enable_reranking=False)
        )
        assert load_count == 0
        assert not reranker.is_loaded
        assert res_no_rr.reranking_enabled is False
        assert all(p.reranker_score is None for p in res_no_rr.results)

        # 2. Enabling reranking loads lazily once and reuses singleton across queries
        res_rr1 = retriever.search_sync(
            RetrievalSearchRequest(query="vector retrieval", enable_reranking=True)
        )
        res_rr2 = retriever.search_sync(
            RetrievalSearchRequest(query="lexical BM25", enable_reranking=True)
        )
        assert load_count == 1
        assert reranker.is_loaded
        assert res_rr1.retrieval_mode == "hybrid+rerank"
        assert res_rr1.results[0].reranker_score == pytest.approx(0.95)
        assert res_rr2.results[0].reranker_score == pytest.approx(0.95)

        # 3. Loading failure raises clear RerankerError instead of faking reranking
        broken_reranker = CrossEncoderReranker(
            model_loader=lambda *_: (_ for _ in ()).throw(RuntimeError("offline weights missing"))
        )
        broken_retriever = HybridRetriever(
            dense_retriever=DenseRetriever(collection_mgr, emb_service),
            lexical_store=bm25_store,
            reranker=broken_reranker,
        )
        with pytest.raises(RerankerError, match="Disable reranking"):
            broken_retriever.search_sync(
                RetrievalSearchRequest(query="vector retrieval", enable_reranking=True)
            )
    finally:
        bm25_store.close()


def test_dual_index_deletion_isolation_and_reconciliation(tmp_path) -> None:
    fake_client, collection_mgr, indexer, deleter, _ = _make_fake_qdrant_setup()
    bm25_store = BM25LexicalStore(db_path=tmp_path / "sync.db")
    sync = DualIndexSynchronizer(indexer, deleter, bm25_store)

    try:
        doc1_chunks = [
            _make_embedded_chunk("d1-0", "doc-1", "one.pdf", 0, "Quantum error correction threshold."),
            _make_embedded_chunk("d1-1", "doc-1", "one.pdf", 1, "Surface code lattice decoding."),
        ]
        doc2_chunks = [
            _make_embedded_chunk("d2-0", "doc-2", "two.pdf", 0, "Transformer attention complexity analysis."),
        ]

        sync.index_document_sync("doc-1", doc1_chunks)
        sync.index_document_sync("doc-2", doc2_chunks)
        assert bm25_store.count_chunks() == 3
        assert len(fake_client.points["knowlith_research"]) == 3

        # Delete doc-1 -> doc-2 stays intact in BOTH Qdrant and SQLite
        del_res = sync.delete_document_sync("doc-1")
        assert del_res.deleted_count == 2
        assert bm25_store.count_chunks() == 1
        assert bm25_store.list_chunk_ids() == {"d2-0"}
        assert len(fake_client.points["knowlith_research"]) == 1

        # Simulate drift/partial failure: insert an orphan into SQLite and wipe Qdrant sync
        orphan = _make_embedded_chunk("orphan-1", "doc-orphan", "orphan.pdf", 0, "Stale orphan text.")
        bm25_store.upsert_chunks([orphan])
        # Also remove d2-0 from SQLite to verify re-population from Qdrant
        bm25_store.delete_document("doc-2")
        assert bm25_store.list_chunk_ids() == {"orphan-1"}

        reconcile = sync.reconcile_from_qdrant_sync()
        assert reconcile.qdrant_points == 1
        assert reconcile.removed_orphans == 1
        assert reconcile.added_or_updated == 1
        assert reconcile.lexical_chunks_after == 1
        assert reconcile.in_sync is True
        assert bm25_store.list_chunk_ids() == {"d2-0"}

        # Explicit failure surfaced via IndexSyncError if SQLite fails during index
        bm25_store.close()
        original_upsert = bm25_store.upsert_chunks
        bm25_store.upsert_chunks = lambda *_: (_ for _ in ()).throw(RuntimeError("disk full"))
        try:
            with pytest.raises(IndexSyncError, match="reconcile"):
                sync.index_document_sync("doc-1", doc1_chunks)
        finally:
            bm25_store.upsert_chunks = original_upsert
    finally:
        bm25_store.close()


def test_retrieval_api_endpoints_end_to_end(tmp_path) -> None:
    fake_client = HybridFakeQdrantClient()
    fake_client_mgr = QdrantClientManager(mode="local", local_path=str(tmp_path / "qdrant"))
    fake_client_mgr._client = fake_client

    fake_emb_mgr = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=lambda *_: FakeTopicEncoder(),
    )
    temp_store = TemporaryDocumentStore(ttl_seconds=3600)
    bm25_store = BM25LexicalStore(db_path=tmp_path / "api_lex.db")

    class BrokenOrWorkingReranker(CrossEncoderReranker):
        pass

    reranker = BrokenOrWorkingReranker(
        model_loader=lambda *_: SimpleNamespace(
            predict=lambda pairs, **kwargs: [float(len(pairs) - idx) for idx in range(len(pairs))]
        )
    )

    chunks = [
        _make_embedded_chunk(
            "api-c1", "doc-api-1", "paper_api.pdf", 0,
            "BM25 lexical scoring detects exact FTS5 parameter identifiers.", start_page=1, end_page=1, section="Abstract"
        ),
        _make_embedded_chunk(
            "api-c2", "doc-api-1", "paper_api.pdf", 1,
            "Dense embeddings map semantic meaning into 384-dimensional cosine space.", start_page=2, end_page=3, section="Methodology"
        ),
    ]
    temp_store.put(
        DocumentExtractionResponse(
            document_id="doc-api-1",
            filename="paper_api.pdf",
            file_size=1024,
            metadata=DocumentMetadata(title="API Test Paper", page_count=3),
            total_pages=3,
            pages=[
                ExtractedPage(page_number=1, text="p1", character_count=2, has_text=True),
                ExtractedPage(page_number=2, text="p2", character_count=2, has_text=True),
                ExtractedPage(page_number=3, text="p3", character_count=2, has_text=True),
            ],
            extraction_status=ExtractionStatus.COMPLETED,
            message="ok",
        )
    )
    assert temp_store.save_embeddings("doc-api-1", chunks) is True

    app.dependency_overrides[get_document_store] = lambda: temp_store
    app.dependency_overrides[get_embedding_model_manager] = lambda: fake_emb_mgr
    app.dependency_overrides[get_qdrant_client_manager] = lambda: fake_client_mgr
    app.dependency_overrides[get_bm25_lexical_store] = lambda: bm25_store
    app.dependency_overrides[get_cross_encoder_reranker] = lambda: reranker

    try:
        with TestClient(app) as client:
            # 1. Dual-index via existing endpoint
            idx_resp = client.post("/api/v1/documents/doc-api-1/index")
            assert idx_resp.status_code == 200
            assert idx_resp.json()["indexed_chunks"] == 2

            # 2. Retrieval status confirms both indexes are populated & in sync
            status_resp = client.get("/api/v1/retrieval/status")
            assert status_resp.status_code == 200
            status_data = status_resp.json()
            assert status_data["dense_available"] is True
            assert status_data["bm25_available"] is True
            assert status_data["indexed_lexical_chunks"] == 2
            assert status_data["qdrant_total_points"] == 2
            assert status_data["indexes_in_sync"] is True

            # 3. Legacy /api/v1/search remains backwards compatible
            legacy_resp = client.post(
                "/api/v1/search",
                json={"query": "384-dimensional cosine space", "top_k": 5},
            )
            assert legacy_resp.status_code == 200
            assert legacy_resp.json()["total_results"] == 2

            # 4. Hybrid retrieval with reranking + section filter
            hybrid_resp = client.post(
                "/api/v1/retrieval/search",
                json={
                    "query": "FTS5 parameter identifiers",
                    "top_k": 5,
                    "enable_hybrid": True,
                    "enable_reranking": True,
                    "section": "Abstract",
                },
            )
            assert hybrid_resp.status_code == 200
            hdata = hybrid_resp.json()
            assert hdata["retrieval_mode"] == "hybrid+rerank"
            assert hdata["reranking_enabled"] is True
            assert hdata["total_results"] == 1
            assert hdata["results"][0]["chunk_id"] == "api-c1"
            assert hdata["results"][0]["reranker_score"] is not None

            # 5. Invalid page range -> HTTP 400
            bad_resp = client.post(
                "/api/v1/retrieval/search",
                json={"query": "test", "start_page": 5, "end_page": 2},
            )
            assert bad_resp.status_code == 400

            # 6. Empty query -> HTTP 422 (Pydantic min_length=1 / validator)
            empty_resp = client.post(
                "/api/v1/retrieval/search",
                json={"query": "   "},
            )
            assert empty_resp.status_code in (400, 422)

            # 7. Delete removes from BOTH Qdrant and SQLite FTS5
            del_resp = client.delete("/api/v1/documents/doc-api-1/vectors")
            assert del_resp.status_code == 200
            status_after = client.get("/api/v1/retrieval/status").json()
            assert status_after["qdrant_total_points"] == 0
            assert status_after["indexed_lexical_chunks"] == 0
            assert status_after["indexes_in_sync"] is True
    finally:
        app.dependency_overrides.clear()
        bm25_store.close()


@pytest.mark.real_qdrant
def test_real_qdrant_and_sqlite_persistence_across_restart(tmp_path) -> None:
    """Real Qdrant local storage + real SQLite FTS5 persistence across client restarts."""
    qdrant_dir = tmp_path / "qdrant_data"
    sqlite_path = tmp_path / "lexical_data.db"

    emb_mgr = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=lambda *_: FakeTopicEncoder(),
    )
    emb_service = EmbeddingService(model_manager=emb_mgr)

    # First lifecycle: index 2 documents into both real Qdrant and real SQLite FTS5
    q_mgr_1 = QdrantClientManager(mode="local", local_path=str(qdrant_dir))
    col_1 = QdrantCollectionManager(q_mgr_1, "knowlith_research", 384)
    lex_1 = BM25LexicalStore(sqlite_path)
    sync_1 = DualIndexSynchronizer(
        VectorIndexer(col_1, "BAAI/bge-small-en-v1.5", 384),
        DocumentVectorDeleter(col_1),
        lex_1,
    )
    try:
        chunks_a = [
            _make_embedded_chunk(
                "ra-1", "doc-ra", "paper_one.pdf", 0,
                "BM25 keyword retrieval relies on SQLite FTS5 inverted index tokens.", 1, 1, "Methodology"
            ),
            _make_embedded_chunk(
                "ra-2", "doc-ra", "paper_one.pdf", 1,
                "Dense semantic embeddings project concepts into 384-d cosine space.", 2, 2, "Introduction"
            ),
        ]
        chunks_b = [
            _make_embedded_chunk(
                "rb-1", "doc-rb", "paper_two.pdf", 0,
                "Ocean glacier melt acceleration affects sea level.", 3, 4, "Results"
            ),
        ]
        sync_1.index_document_sync("doc-ra", chunks_a)
        sync_1.index_document_sync("doc-rb", chunks_b)
        st1 = col_1.get_status()
        assert st1.total_points == 3
        assert st1.distance_metric == "COSINE"
        assert lex_1.count_chunks() == 3
    finally:
        lex_1.close()
        q_mgr_1.close()

    # Second lifecycle: simulated backend restart reading the same local disk directories
    q_mgr_2 = QdrantClientManager(mode="local", local_path=str(qdrant_dir))
    col_2 = QdrantCollectionManager(q_mgr_2, "knowlith_research", 384)
    lex_2 = BM25LexicalStore(sqlite_path)
    reranker = CrossEncoderReranker()
    retriever = HybridRetriever(
        dense_retriever=DenseRetriever(col_2, emb_service),
        lexical_store=lex_2,
        reranker=reranker,
    )
    sync_2 = DualIndexSynchronizer(
        VectorIndexer(col_2, "BAAI/bge-small-en-v1.5", 384),
        DocumentVectorDeleter(col_2),
        lex_2,
    )
    try:
        dense_res = retriever.search_sync(
            RetrievalSearchRequest(query="semantic vector embedding", enable_hybrid=False)
        )
        assert dense_res.retrieval_mode == "dense"
        assert dense_res.total_results >= 1

        bm25_res = retriever.search_sync(
            RetrievalSearchRequest(query="inverted SQLite FTS5"), mode_override="bm25"
        )
        assert bm25_res.retrieval_mode == "bm25"
        assert [r.chunk_id for r in bm25_res.results] == ["ra-1"]

        hybrid_res = retriever.search_sync(
            RetrievalSearchRequest(query="SQLite FTS5 semantic embeddings", enable_hybrid=True)
        )
        assert hybrid_res.retrieval_mode == "hybrid"
        assert hybrid_res.dense_candidates_count >= 1
        assert hybrid_res.bm25_candidates_count >= 1

        # Isolated delete of doc-ra leaves doc-rb intact in both stores
        sync_2.delete_document_sync("doc-ra")
        assert col_2.get_status().total_points == 1
        assert lex_2.count_chunks() == 1
        after_del = retriever.search_sync(
            RetrievalSearchRequest(query="glacier sea level", enable_hybrid=True)
        )
        assert [r.chunk_id for r in after_del.results] == ["rb-1"]
    finally:
        lex_2.close()
        q_mgr_2.close()


@pytest.mark.real_reranker
@pytest.mark.skipif(
    os.getenv("KNOWLITH_RUN_REAL_MODEL_TESTS") != "1",
    reason="Set KNOWLITH_RUN_REAL_MODEL_TESTS=1 to run actual cross-encoder/ms-marco-MiniLM-L-6-v2 inference.",
)
def test_real_cross_encoder_reranker_inference() -> None:
    """Optional real integration test loading cross-encoder/ms-marco-MiniLM-L-6-v2 on CPU."""
    from app.services.retrieval.fusion import FusedCandidate

    reranker = CrossEncoderReranker(
        model_name="cross-encoder/ms-marco-MiniLM-L-6-v2",
        device="cpu",
        default_top_k=5,
    )
    cands = [
        FusedCandidate(
            chunk_id="irrelevant",
            document_id="doc-1",
            filename="p.pdf",
            chunk_index=0,
            text="The recipe for sourdough bread requires flour, water, and wild yeast fermentation.",
            token_count=12,
            start_page=1,
            end_page=1,
            source_pages=[1],
            section="Appendix",
            dense_rank=1,
            dense_score=0.5,
            bm25_rank=None,
            bm25_score=None,
            rrf_score=0.016,
            retrieval_sources=["dense"],
        ),
        FusedCandidate(
            chunk_id="relevant",
            document_id="doc-1",
            filename="p.pdf",
            chunk_index=1,
            text="Reciprocal Rank Fusion combines dense vector search with BM25 lexical matching.",
            token_count=11,
            start_page=2,
            end_page=2,
            source_pages=[2],
            section="Methodology",
            dense_rank=2,
            dense_score=0.45,
            bm25_rank=1,
            bm25_score=4.5,
            rrf_score=0.015,
            retrieval_sources=["dense", "bm25"],
        ),
    ]
    reranked = reranker.rerank("How does Reciprocal Rank Fusion combine BM25 and dense search?", cands)
    assert reranked[0].chunk_id == "relevant"
    assert reranked[0].reranker_score > reranked[1].reranker_score
