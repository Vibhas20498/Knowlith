"""Unit and API integration tests for Qdrant vector store services (mocked Qdrant)."""

from datetime import datetime, timezone
import math
from types import SimpleNamespace

import pymupdf
import pytest
from fastapi.testclient import TestClient
from qdrant_client.models import Distance

from app.api.v1.dependencies import (
    get_document_store,
    get_embedding_model_manager,
    get_qdrant_client_manager,
)
from app.main import app
from app.models.embedding import EmbeddedChunk
from app.services.document_store import TemporaryDocumentStore
from app.services.embeddings import EmbeddingModelManager, EmbeddingService
from app.services.vector_store import (
    CollectionConfigError,
    DocumentVectorDeleter,
    QdrantClientManager,
    QdrantCollectionManager,
    SemanticSearchService,
    VectorIndexer,
    VectorStoreConfigError,
    VectorStoreConnectionError,
    VectorValidationError,
    build_deterministic_point_id,
)


def _unit_vector(seed: int = 1, dim: int = 384) -> list[float]:
    raw = [float((d % 5) + seed) for d in range(dim)]
    norm = math.sqrt(sum(v * v for v in raw))
    return [v / norm for v in raw]


def _make_embedded_chunk(
    chunk_id: str = "chunk-1",
    document_id: str = "doc-1",
    filename: str = "paper.pdf",
    chunk_index: int = 0,
    text: str = "Retrieval-augmented generation anchors claims to source pages.",
    start_page: int = 1,
    end_page: int = 2,
    section: str | None = "Methodology",
    vector: list[float] | None = None,
    embedding_dimension: int = 384,
) -> EmbeddedChunk:
    return EmbeddedChunk(
        chunk_id=chunk_id,
        document_id=document_id,
        filename=filename,
        chunk_index=chunk_index,
        text=text,
        token_count=9,
        start_page=start_page,
        end_page=end_page,
        source_pages=list(range(start_page, end_page + 1)),
        section=section,
        embedding_model="BAAI/bge-small-en-v1.5",
        embedding_dimension=embedding_dimension,
        vector=vector if vector is not None else _unit_vector(seed=chunk_index + 1),
        created_at=datetime.now(timezone.utc),
    )


class FakeQdrantClient:
    """In-memory mock mimicking qdrant_client.QdrantClient behavior for unit tests."""

    def __init__(self, fail_on_upsert: bool = False) -> None:
        self.collections: dict[str, dict] = {}
        self.points: dict[str, dict[str, dict]] = {}
        self.payload_indexes: dict[str, list[str]] = {}
        self.upsert_calls: list[int] = []
        self.fail_on_upsert = fail_on_upsert
        self.closed = False

    def collection_exists(self, collection_name: str) -> bool:
        return collection_name in self.collections

    def create_collection(self, collection_name: str, vectors_config) -> None:
        self.collections[collection_name] = {
            "size": vectors_config.size,
            "distance": vectors_config.distance,
        }
        self.points[collection_name] = {}
        self.payload_indexes[collection_name] = []

    def get_collection(self, collection_name: str):
        cfg = self.collections[collection_name]
        return SimpleNamespace(
            config=SimpleNamespace(
                params=SimpleNamespace(
                    vectors=SimpleNamespace(size=cfg["size"], distance=cfg["distance"])
                )
            )
        )

    def create_payload_index(self, collection_name: str, field_name: str, field_schema) -> None:
        self.payload_indexes.setdefault(collection_name, []).append(field_name)

    def upsert(self, collection_name: str, points, wait: bool = True) -> None:
        if self.fail_on_upsert:
            raise RuntimeError("Simulated Qdrant write failure")
        self.upsert_calls.append(len(points))
        bucket = self.points[collection_name]
        for pt in points:
            bucket[str(pt.id)] = {
                "id": str(pt.id),
                "vector": list(pt.vector),
                "payload": dict(pt.payload or {}),
            }

    def count(self, collection_name: str, count_filter=None, exact: bool = True):
        bucket = self.points.get(collection_name, {})
        matched = self._filter_points(bucket.values(), count_filter)
        return SimpleNamespace(count=len(matched))

    def query_points(
        self,
        collection_name: str,
        query: list[float],
        query_filter=None,
        limit: int = 5,
        with_payload: bool = True,
        with_vectors: bool = False,
    ):
        bucket = self.points.get(collection_name, {})
        matched = self._filter_points(bucket.values(), query_filter)
        scored = []
        for item in matched:
            score = sum(a * b for a, b in zip(query, item["vector"]))
            scored.append(
                SimpleNamespace(
                    id=item["id"],
                    score=score,
                    payload=item["payload"] if with_payload else None,
                )
            )
        scored.sort(key=lambda s: s.score, reverse=True)
        return SimpleNamespace(points=scored[:limit])

    def delete(self, collection_name: str, points_selector, wait: bool = True) -> None:
        doc_filter = getattr(points_selector, "filter", points_selector)
        bucket = self.points.get(collection_name, {})
        to_delete = [
            pt["id"] for pt in self._filter_points(bucket.values(), doc_filter)
        ]
        for pid in to_delete:
            del bucket[pid]

    def close(self) -> None:
        self.closed = True

    @staticmethod
    def _filter_points(items, q_filter):
        if q_filter is None:
            return list(items)
        must = getattr(q_filter, "must", None) or []
        result = []
        for item in items:
            ok = True
            for cond in must:
                key = cond.key
                expected = cond.match.value
                if item["payload"].get(key) != expected:
                    ok = False
                    break
            if ok:
                result.append(item)
        return result


class FakeSentenceTransformer:
    """Deterministic lightweight embedding model stand-in for API tests."""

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
        for idx, text in enumerate(texts):
            seed = (sum(ord(c) for c in text) + idx) % 13 + 1
            vectors.append(_unit_vector(seed=seed, dim=384))
        return vectors


def _make_mock_managers(fake_client: FakeQdrantClient | None = None):
    client = fake_client or FakeQdrantClient()
    client_manager = QdrantClientManager(
        mode="local",
        local_path="./tmp_unused",
        local_client_factory=lambda _path: client,
    )
    collection_manager = QdrantCollectionManager(
        client_manager=client_manager,
        collection_name="knowlith_research",
        vector_dimension=384,
        distance=Distance.COSINE,
    )
    return client, client_manager, collection_manager


def test_collection_creation_reuse_and_validation() -> None:
    """Collection is created with 384 COSINE, reused safely, and rejects mismatches."""
    fake_client, _, col_mgr = _make_mock_managers()

    col_mgr.ensure_collection()
    assert fake_client.collection_exists("knowlith_research")
    assert fake_client.collections["knowlith_research"]["size"] == 384
    assert fake_client.collections["knowlith_research"]["distance"] == Distance.COSINE
    assert set(fake_client.payload_indexes["knowlith_research"]) == {
        "document_id",
        "filename",
        "section",
    }

    # Reusing the existing valid collection succeeds without resetting points.
    fake_client.points["knowlith_research"]["p1"] = {"id": "p1", "vector": _unit_vector(), "payload": {}}
    col_mgr.ensure_collection()
    assert "p1" in fake_client.points["knowlith_research"]

    # Wrong dimension or wrong distance metric triggers CollectionConfigError.
    bad_dim_mgr = QdrantCollectionManager(
        client_manager=col_mgr.client_manager,
        collection_name="knowlith_research",
        vector_dimension=768,
        distance=Distance.COSINE,
    )
    with pytest.raises(CollectionConfigError, match="384"):
        bad_dim_mgr.ensure_collection()

    bad_dist_mgr = QdrantCollectionManager(
        client_manager=col_mgr.client_manager,
        collection_name="knowlith_research",
        vector_dimension=384,
        distance=Distance.EUCLID,
    )
    with pytest.raises(CollectionConfigError, match="Cosine"):
        bad_dist_mgr.ensure_collection()


def test_deterministic_point_ids_batch_upsert_and_no_duplicates() -> None:
    """Deterministic UUIDv5 prevents duplicate points across repeated indexing."""
    fake_client, _, col_mgr = _make_mock_managers()
    indexer = VectorIndexer(collection_manager=col_mgr, batch_size=2)

    chunks = [
        _make_embedded_chunk(chunk_id=f"c-{i}", chunk_index=i, start_page=i + 1, end_page=i + 1)
        for i in range(5)
    ]

    first_res = indexer.index_chunks_sync("doc-1", chunks)
    assert first_res.status == "indexed"
    assert first_res.total_chunks == 5
    assert first_res.indexed_chunks == 5
    assert first_res.failed_chunks == 0
    assert fake_client.upsert_calls == [2, 2, 1]
    assert len(fake_client.points["knowlith_research"]) == 5

    # Re-indexing same chunks updates existing deterministic IDs without duplicates.
    second_res = indexer.index_chunks_sync("doc-1", chunks)
    assert second_res.indexed_chunks == 5
    assert len(fake_client.points["knowlith_research"]) == 5

    id_a = build_deterministic_point_id("doc-1", "c-0")
    id_b = build_deterministic_point_id("doc-1", "c-0")
    assert id_a == id_b
    payload = fake_client.points["knowlith_research"][id_a]["payload"]
    assert payload["chunk_id"] == "c-0"
    assert payload["document_id"] == "doc-1"
    assert payload["source_pages"] == [1]
    assert payload["section"] == "Methodology"


def test_invalid_vector_dimensions_and_non_finite_values_rejected() -> None:
    """Indexer rejects vectors with wrong length or NaN/Inf values."""
    _, _, col_mgr = _make_mock_managers()
    indexer = VectorIndexer(collection_manager=col_mgr)

    wrong_dim = _make_embedded_chunk(vector=[0.1] * 128, embedding_dimension=384)
    with pytest.raises(VectorValidationError, match="dimension 128"):
        indexer.index_chunks_sync("doc-1", [wrong_dim])

    nan_vec = _unit_vector()
    nan_vec[10] = float("nan")
    bad_float = _make_embedded_chunk(vector=nan_vec)
    with pytest.raises(VectorValidationError, match="non-finite"):
        indexer.index_chunks_sync("doc-1", [bad_float])


def test_semantic_search_document_filter_empty_query_and_missing_collection() -> None:
    """Search handles empty query, missing collection, cosine ranking, and doc filtering."""
    fake_client, _, col_mgr = _make_mock_managers()
    emb_mgr = EmbeddingModelManager(model_loader=lambda _m, _d: FakeSentenceTransformer())
    emb_service = EmbeddingService(model_manager=emb_mgr)
    search_service = SemanticSearchService(col_mgr, emb_service)

    with pytest.raises(VectorValidationError, match="empty"):
        search_service.search_sync("   ")

    # Missing collection returns graceful 0 results.
    missing_res = search_service.search_sync("transformer retrieval")
    assert missing_res.total_results == 0
    assert missing_res.results == []

    # Index chunks across two documents.
    indexer = VectorIndexer(collection_manager=col_mgr)
    indexer.index_chunks_sync(
        "doc-a",
        [_make_embedded_chunk(chunk_id="ca", document_id="doc-a", filename="a.pdf", text="Paper A passage")],
    )
    indexer.index_chunks_sync(
        "doc-b",
        [_make_embedded_chunk(chunk_id="cb", document_id="doc-b", filename="b.pdf", text="Paper B passage")],
    )

    all_res = search_service.search_sync("query text", top_k=5)
    assert all_res.total_results == 2
    assert {r.document_id for r in all_res.results} == {"doc-a", "doc-b"}

    filtered_res = search_service.search_sync("query text", top_k=5, document_id="doc-b")
    assert filtered_res.total_results == 1
    assert filtered_res.results[0].document_id == "doc-b"
    assert filtered_res.results[0].filename == "b.pdf"
    assert filtered_res.results[0].source_pages == [1, 2]
    assert "vector" not in filtered_res.results[0].model_dump()


def test_document_vector_deletion_is_isolated() -> None:
    """Deleting one document's vectors preserves all other documents' vectors."""
    fake_client, _, col_mgr = _make_mock_managers()
    indexer = VectorIndexer(collection_manager=col_mgr)
    deleter = DocumentVectorDeleter(collection_manager=col_mgr)

    indexer.index_chunks_sync(
        "doc-1",
        [
            _make_embedded_chunk(chunk_id="c1", document_id="doc-1"),
            _make_embedded_chunk(chunk_id="c2", document_id="doc-1", chunk_index=1),
        ],
    )
    indexer.index_chunks_sync(
        "doc-2",
        [_make_embedded_chunk(chunk_id="c3", document_id="doc-2")],
    )

    del_res = deleter.delete_document_vectors_sync("doc-1")
    assert del_res.status == "deleted"
    assert del_res.deleted_count == 2
    assert len(fake_client.points["knowlith_research"]) == 1

    remaining_payload = next(iter(fake_client.points["knowlith_research"].values()))["payload"]
    assert remaining_payload["document_id"] == "doc-2"


def test_cloud_config_validation_and_connection_failure() -> None:
    """Cloud mode requires URL & API key and never falls back silently to local."""
    with pytest.raises(VectorStoreConfigError, match="QDRANT_URL"):
        QdrantClientManager(mode="cloud", url="", api_key="secret")

    with pytest.raises(VectorStoreConfigError, match="QDRANT_API_KEY"):
        QdrantClientManager(mode="cloud", url="https://example.qdrant.io", api_key="")

    failing_mgr = QdrantClientManager(
        mode="local",
        local_path="./tmp_fail",
        local_client_factory=lambda _p: (_ for _ in ()).throw(ConnectionError("Qdrant down")),
    )
    with pytest.raises(VectorStoreConnectionError, match="Qdrant down"):
        failing_mgr.get_client()

    col_mgr = QdrantCollectionManager(client_manager=failing_mgr)
    status = col_mgr.get_status()
    assert status.connected is False
    assert "Qdrant down" in status.message


def test_full_api_pipeline_upload_chunk_embed_index_search_delete(tmp_path) -> None:
    """API integration test covering upload -> chunk -> embed -> index -> search -> delete."""
    store = TemporaryDocumentStore(ttl_seconds=600, max_items=20)
    fake_qdrant = FakeQdrantClient()
    qdrant_mgr = QdrantClientManager(
        mode="local",
        local_path=tmp_path,
        local_client_factory=lambda _p: fake_qdrant,
    )
    emb_mgr = EmbeddingModelManager(model_loader=lambda _m, _d: FakeSentenceTransformer())

    app.dependency_overrides.clear()
    app.dependency_overrides[get_document_store] = lambda: store
    app.dependency_overrides[get_qdrant_client_manager] = lambda: qdrant_mgr
    app.dependency_overrides[get_embedding_model_manager] = lambda: emb_mgr

    doc = pymupdf.open()
    try:
        p1 = doc.new_page()
        p1.insert_textbox(
            pymupdf.Rect(50, 50, 545, 750),
            "Abstract\nKnowlith indexes research chunks in Qdrant for cosine search.",
            fontsize=11,
        )
        pdf_bytes = doc.tobytes()
    finally:
        doc.close()

    with TestClient(app) as client:
        # Missing / unembedded checks
        assert client.post("/api/v1/documents/missing-doc/index").status_code == 404

        upload_resp = client.post(
            "/api/v1/documents/upload",
            files={"file": ("qdrant_paper.pdf", pdf_bytes, "application/pdf")},
        )
        assert upload_resp.status_code == 200
        doc_id = upload_resp.json()["document_id"]

        assert client.post(f"/api/v1/documents/{doc_id}/index").status_code == 400
        assert client.post(f"/api/v1/documents/{doc_id}/chunk").status_code == 200
        assert client.post(f"/api/v1/documents/{doc_id}/embed").status_code == 200

        index_resp = client.post(f"/api/v1/documents/{doc_id}/index")
        assert index_resp.status_code == 200
        index_data = index_resp.json()
        assert index_data["status"] == "indexed"
        assert index_data["collection_name"] == "knowlith_research"
        assert index_data["indexed_chunks"] >= 1

        status_resp = client.get("/api/v1/vector-store/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["connected"] is True
        assert status_resp.json()["total_points"] == index_data["indexed_chunks"]

        search_resp = client.post(
            "/api/v1/search",
            json={"query": "cosine search in Qdrant", "top_k": 3, "document_id": doc_id},
        )
        assert search_resp.status_code == 200
        assert search_resp.json()["total_results"] >= 1
        assert search_resp.json()["results"][0]["filename"] == "qdrant_paper.pdf"

        del_resp = client.delete(f"/api/v1/documents/{doc_id}/vectors")
        assert del_resp.status_code == 200
        assert del_resp.json()["deleted_count"] == index_data["indexed_chunks"]

        after_status = client.get("/api/v1/vector-store/status")
        assert after_status.json()["total_points"] == 0

    app.dependency_overrides.clear()
