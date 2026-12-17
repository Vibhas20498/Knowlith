"""Real local persistent Qdrant integration tests (no mocks, no cloud account)."""

from datetime import datetime, timezone
import math

import pytest
from qdrant_client.models import Distance

from app.models.embedding import EmbeddedChunk
from app.services.embeddings import EmbeddingModelManager, EmbeddingService
from app.services.vector_store import (
    DocumentVectorDeleter,
    QdrantClientManager,
    QdrantCollectionManager,
    SemanticSearchService,
    VectorIndexer,
)


class DeterministicTopicEncoder:
    """Offline deterministic 384-d encoder preserving topic similarity for local Qdrant tests."""

    def get_embedding_dimension(self) -> int:
        return 384

    def encode(
        self,
        texts: list[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        vectors = []
        for text in texts:
            lower = text.lower()
            vec = [0.01] * 384
            if "qdrant" in lower or "vector" in lower:
                for i in range(0, 128):
                    vec[i] = 1.0
            if "citation" in lower or "page" in lower:
                for i in range(128, 256):
                    vec[i] = 1.0
            if "biology" in lower or "genome" in lower:
                for i in range(256, 384):
                    vec[i] = 1.0
            norm = math.sqrt(sum(v * v for v in vec))
            vectors.append([v / norm for v in vec])
        return vectors


def _make_chunk(
    chunk_id: str,
    doc_id: str,
    filename: str,
    idx: int,
    text: str,
    page: int,
    section: str | None,
    vector: list[float],
) -> EmbeddedChunk:
    return EmbeddedChunk(
        chunk_id=chunk_id,
        document_id=doc_id,
        filename=filename,
        chunk_index=idx,
        text=text,
        token_count=len(text.split()),
        start_page=page,
        end_page=page,
        source_pages=[page],
        section=section,
        embedding_model="BAAI/bge-small-en-v1.5",
        embedding_dimension=384,
        vector=vector,
        created_at=datetime.now(timezone.utc),
    )


@pytest.mark.real_qdrant
def test_real_local_qdrant_persistence_across_restarts(tmp_path) -> None:
    """Verify real local QdrantClient persists vectors, deduplicates, searches, and deletes across restarts."""
    db_dir = tmp_path / "qdrant_local_db"
    encoder = DeterministicTopicEncoder()
    emb_mgr = EmbeddingModelManager(model_loader=lambda _m, _d: encoder)
    emb_service = EmbeddingService(model_manager=emb_mgr)

    texts = [
        "Qdrant stores normalized vector embeddings for fast cosine retrieval.",
        "Academic citations anchor answers to exact source page numbers.",
        "Genomic sequencing pipelines analyze cellular biology.",
    ]
    vecs = emb_service.generate_embeddings(texts)

    chunks_doc1 = [
        _make_chunk("c1", "doc-1", "vector_rag.pdf", 0, texts[0], 1, "Methodology", vecs[0]),
        _make_chunk("c2", "doc-1", "vector_rag.pdf", 1, texts[1], 2, "Introduction", vecs[1]),
    ]
    chunks_doc2 = [
        _make_chunk("c3", "doc-2", "bio_paper.pdf", 0, texts[2], 4, "Results", vecs[2]),
    ]

    # Session 1: Create local client, index both docs, re-index doc-1 to confirm no duplicates, then close.
    mgr_session_1 = QdrantClientManager(mode="local", local_path=db_dir)
    col_session_1 = QdrantCollectionManager(
        client_manager=mgr_session_1,
        collection_name="knowlith_research",
        vector_dimension=384,
        distance=Distance.COSINE,
    )
    indexer_1 = VectorIndexer(collection_manager=col_session_1, batch_size=2)

    res1 = indexer_1.index_chunks_sync("doc-1", chunks_doc1)
    res1_dup = indexer_1.index_chunks_sync("doc-1", chunks_doc1)
    res2 = indexer_1.index_chunks_sync("doc-2", chunks_doc2)

    assert res1.indexed_chunks == 2
    assert res1_dup.indexed_chunks == 2
    assert res2.indexed_chunks == 1

    status_1 = col_session_1.get_status()
    assert status_1.connected is True
    assert status_1.collection_exists is True
    assert status_1.total_points == 3  # No duplicate from re-indexing doc-1
    mgr_session_1.close()

    # Session 2: Reopen a brand new QdrantClient pointing to the exact same local directory.
    mgr_session_2 = QdrantClientManager(mode="local", local_path=db_dir)
    col_session_2 = QdrantCollectionManager(
        client_manager=mgr_session_2,
        collection_name="knowlith_research",
        vector_dimension=384,
        distance=Distance.COSINE,
    )
    try:
        status_2 = col_session_2.get_status()
        assert status_2.connected is True
        assert status_2.total_points == 3

        search_service = SemanticSearchService(col_session_2, emb_service)
        search_res = search_service.search_sync("vector search in Qdrant", top_k=2)
        assert search_res.total_results == 2
        assert search_res.results[0].chunk_id == "c1"
        assert search_res.results[0].filename == "vector_rag.pdf"
        assert search_res.results[0].section == "Methodology"
        assert search_res.results[0].source_pages == [1]

        filtered_res = search_service.search_sync(
            "vector search", top_k=5, document_id="doc-2"
        )
        assert filtered_res.total_results == 1
        assert filtered_res.results[0].document_id == "doc-2"

        # Delete doc-1 and confirm doc-2 remains untouched.
        deleter = DocumentVectorDeleter(col_session_2)
        del_res = deleter.delete_document_vectors_sync("doc-1")
        assert del_res.status == "deleted"
        assert del_res.deleted_count == 2

        status_after_del = col_session_2.get_status()
        assert status_after_del.total_points == 1
    finally:
        mgr_session_2.close()
