"""Automated tests for the Phase 4 Embedding Generation Engine and API."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import math
import os

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.documents import (
    get_document_store,
    get_embedding_model_manager,
)
from app.main import app
from app.models.chunk import DocumentChunkingResponse, TextChunk
from app.services.document_store import TemporaryDocumentStore
from app.services.embeddings import (
    EmbeddingModelLoadError,
    EmbeddingModelManager,
    EmbeddingService,
    EmbeddingValidationError,
)


class FakeSentenceTransformer:
    """Deterministic lightweight stand-in for SentenceTransformer in unit tests."""

    def __init__(self, dimension: int = 384, return_unnormalized: bool = False) -> None:
        self.dimension = dimension
        self.return_unnormalized = return_unnormalized
        self.encode_calls: list[dict] = []

    def get_sentence_embedding_dimension(self) -> int:
        return self.dimension

    def encode(
        self,
        texts: list[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
        show_progress_bar: bool = False,
    ) -> list[list[float]]:
        self.encode_calls.append(
            {
                "count": len(texts),
                "batch_size": batch_size,
                "normalize_embeddings": normalize_embeddings,
                "show_progress_bar": show_progress_bar,
            }
        )
        vectors: list[list[float]] = []
        for idx, text in enumerate(texts):
            seed = float((sum(ord(ch) for ch in text) + idx) % 100 + 1)
            raw = [seed + (d % 7) * 0.1 for d in range(self.dimension)]
            if normalize_embeddings and not self.return_unnormalized:
                norm = math.sqrt(sum(v * v for v in raw))
                raw = [v / norm for v in raw]
            vectors.append(raw)
        return vectors


def _make_chunk(index: int, text: str, start_page: int = 1, end_page: int = 1) -> TextChunk:
    return TextChunk(
        chunk_id=f"chunk-{index}",
        document_id="doc-embed-1",
        filename="research_paper.pdf",
        chunk_index=index,
        text=text,
        token_count=max(1, len(text.split())),
        start_page=start_page,
        end_page=end_page,
        source_pages=list(range(start_page, end_page + 1)),
        section="Methodology" if index > 0 else "Abstract",
        created_at=datetime.now(timezone.utc),
    )


def _build_pdf_bytes(pages_text: list[str | None]) -> bytes:
    doc = pymupdf.open()
    try:
        for text in pages_text:
            page = doc.new_page()
            if text:
                rect = pymupdf.Rect(50, 50, page.rect.width - 50, page.rect.height - 50)
                page.insert_textbox(rect, text, fontsize=11)
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture()
def api_client() -> tuple[TestClient, TemporaryDocumentStore, FakeSentenceTransformer]:
    store = TemporaryDocumentStore(ttl_seconds=600, max_items=20)
    fake_model = FakeSentenceTransformer(dimension=384)
    load_counter = {"count": 0}

    def fake_loader(model_name: str, device: str) -> FakeSentenceTransformer:
        load_counter["count"] += 1
        return fake_model

    manager = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=fake_loader,
    )

    app.dependency_overrides.clear()
    app.dependency_overrides[get_document_store] = lambda: store
    app.dependency_overrides[get_embedding_model_manager] = lambda: manager

    with TestClient(app) as client:
        yield client, store, fake_model

    app.dependency_overrides.clear()


def test_successful_384d_normalized_batch_embedding() -> None:
    """Service generates normalized 384-d vectors in configurable batches."""
    fake_model = FakeSentenceTransformer(dimension=384)
    manager = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
        model_loader=lambda _m, _d: fake_model,
    )
    service = EmbeddingService(model_manager=manager, batch_size=2, expected_dimension=384)

    texts = [
        "Retrieval-augmented generation improves factual accuracy.",
        "Academic papers organize arguments into structured sections.",
        "Page citations anchor answers to verifiable evidence.",
    ]
    vectors = service.generate_embeddings(texts)

    assert len(vectors) == 3
    assert fake_model.encode_calls[0]["batch_size"] == 2
    assert fake_model.encode_calls[0]["normalize_embeddings"] is True

    for vec in vectors:
        assert len(vec) == 384
        l2_norm = math.sqrt(sum(v * v for v in vec))
        assert math.isclose(l2_norm, 1.0, abs_tol=1e-3)


def test_empty_whitespace_and_invalid_inputs_rejected() -> None:
    """Empty lists, blank/whitespace strings, non-strings, and bad outputs fail cleanly."""
    fake_model = FakeSentenceTransformer(dimension=384)
    manager = EmbeddingModelManager(model_loader=lambda _m, _d: fake_model)
    service = EmbeddingService(model_manager=manager)

    with pytest.raises(EmbeddingValidationError):
        service.generate_embeddings([])

    with pytest.raises(EmbeddingValidationError):
        service.generate_embeddings([""])

    with pytest.raises(EmbeddingValidationError):
        service.generate_embeddings(["   \n\t  "])

    with pytest.raises(EmbeddingValidationError):
        service.generate_embeddings(["valid text", 123])  # type: ignore[list-item]


def test_dimension_mismatch_and_unnormalized_output_rejected() -> None:
    """Service rejects vectors with wrong dimensions or unnormalized magnitudes."""
    bad_dim_model = FakeSentenceTransformer(dimension=256)
    bad_dim_manager = EmbeddingModelManager(
        expected_dimension=384,
        model_loader=lambda _m, _d: bad_dim_model,
    )
    with pytest.raises(EmbeddingModelLoadError, match="384"):
        bad_dim_manager.get_model()

    unnormalized_model = FakeSentenceTransformer(
        dimension=384, return_unnormalized=True
    )
    unnorm_manager = EmbeddingModelManager(
        expected_dimension=384,
        model_loader=lambda _m, _d: unnormalized_model,
    )
    service = EmbeddingService(
        model_manager=unnorm_manager, expected_dimension=384, normalize_embeddings=True
    )
    with pytest.raises(EmbeddingValidationError, match="L2-normalized"):
        service.generate_embeddings(["unnormalized output test"])


def test_model_initialization_reused_across_concurrent_requests() -> None:
    """Model loader runs once even under concurrent calls, and never reloads."""
    load_count = {"calls": 0}
    fake_model = FakeSentenceTransformer(dimension=384)

    def counted_loader(model_name: str, device: str) -> FakeSentenceTransformer:
        load_count["calls"] += 1
        return fake_model

    manager = EmbeddingModelManager(model_loader=counted_loader)
    service = EmbeddingService(model_manager=manager, batch_size=2)

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(service.generate_embeddings, [f"Concurrent research text {i}"])
            for i in range(8)
        ]
        results = [fut.result() for fut in futures]

    assert load_count["calls"] == 1
    assert len(results) == 8
    assert manager.is_loaded is True


def test_model_loading_failure_does_not_fallback_silently() -> None:
    """If the configured model fails to load, an explicit error is raised."""
    def failing_loader(model_name: str, device: str) -> None:
        raise OSError("Simulated missing or offline model weight")

    manager = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        model_loader=failing_loader,
    )
    service = EmbeddingService(model_manager=manager)

    with pytest.raises(EmbeddingModelLoadError, match="BAAI/bge-small-en-v1.5"):
        service.generate_embeddings(["Test sentence"])

    assert manager.is_loaded is False


def test_metadata_preservation_on_multiple_chunks() -> None:
    """EmbeddedChunk records and API summaries preserve all chunk & page metadata."""
    fake_model = FakeSentenceTransformer(dimension=384)
    manager = EmbeddingModelManager(model_loader=lambda _m, _d: fake_model)
    service = EmbeddingService(model_manager=manager, batch_size=2)

    chunking_response = DocumentChunkingResponse(
        document_id="doc-embed-1",
        filename="research_paper.pdf",
        chunk_size=800,
        chunk_overlap=120,
        total_chunks=3,
        chunks=[
            _make_chunk(0, "Abstract chunk text.", 1, 1),
            _make_chunk(1, "Methodology chunk spanning pages.", 1, 2),
            _make_chunk(2, "Final methodology results.", 2, 3),
        ],
        message="ok",
    )

    records, api_response = asyncio.run(service.embed_document_chunks(chunking_response))

    assert api_response.total_chunks_processed == 3
    assert api_response.embedding_dimension == 384
    assert api_response.normalized is True
    assert api_response.sample_vector_preview is not None
    assert len(api_response.sample_vector_preview) == 5

    for idx, (record, summary) in enumerate(zip(records, api_response.chunks, strict=True)):
        assert record.chunk_id == f"chunk-{idx}"
        assert record.document_id == "doc-embed-1"
        assert record.filename == "research_paper.pdf"
        assert record.chunk_index == idx
        assert record.embedding_model == "BAAI/bge-small-en-v1.5"
        assert record.embedding_dimension == 384
        assert len(record.vector) == 384
        assert summary.source_pages == record.source_pages
        assert summary.section == record.section
        assert "vector" not in summary.model_dump()


def test_api_upload_chunk_then_embed_integration(
    api_client: tuple[TestClient, TemporaryDocumentStore, FakeSentenceTransformer],
) -> None:
    """Full API flow: upload PDF -> generate chunks -> generate embeddings."""
    client, store, fake_model = api_client

    pdf_bytes = _build_pdf_bytes(
        [
            "Abstract\nKnowlith embeds research chunks into 384-dimensional vectors.",
            "1. Introduction\nNormalized embeddings allow fast cosine similarity search.",
        ]
    )

    upload_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("embed_paper.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_id = upload_resp.json()["document_id"]

    chunk_resp = client.post(f"/api/v1/documents/{doc_id}/chunk")
    assert chunk_resp.status_code == 200
    chunk_count = chunk_resp.json()["total_chunks"]
    assert chunk_count >= 2

    embed_resp = client.post(f"/api/v1/documents/{doc_id}/embed")
    assert embed_resp.status_code == 200
    embed_data = embed_resp.json()

    assert embed_data["document_id"] == doc_id
    assert embed_data["filename"] == "embed_paper.pdf"
    assert embed_data["embedding_model"] == "BAAI/bge-small-en-v1.5"
    assert embed_data["embedding_dimension"] == 384
    assert embed_data["normalized"] is True
    assert embed_data["device"] == "cpu"
    assert embed_data["total_chunks_processed"] == chunk_count
    assert embed_data["processing_status"] == "completed"
    assert embed_data["processing_time_ms"] >= 0.0
    assert len(embed_data["chunks"]) == chunk_count
    for chunk_summary in embed_data["chunks"]:
        assert "vector" not in chunk_summary
        assert chunk_summary["embedding_dimension"] == 384

    # Verify full 384-d vectors are retained in temporary store for Phase 5.
    stored_embeddings = store.get_embeddings(doc_id)
    assert stored_embeddings is not None
    assert len(stored_embeddings) == chunk_count
    assert len(stored_embeddings[0].vector) == 384
    assert len(fake_model.encode_calls) == 1


def test_api_embed_error_and_no_chunks_cases(
    api_client: tuple[TestClient, TemporaryDocumentStore, FakeSentenceTransformer],
) -> None:
    """Missing documents return 404, unchunked return 400, and 0-chunk docs handle gracefully."""
    client, _, _ = api_client

    missing_resp = client.post("/api/v1/documents/missing-doc/embed")
    assert missing_resp.status_code == 404

    # Upload readable PDF, skip chunking, try embedding directly -> 400.
    readable_pdf = _build_pdf_bytes(["Some research content."])
    upload_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("unchunked.pdf", readable_pdf, "application/pdf")},
    )
    unchunked_id = upload_resp.json()["document_id"]
    unchunked_embed_resp = client.post(f"/api/v1/documents/{unchunked_id}/embed")
    assert unchunked_embed_resp.status_code == 400
    assert "chunk" in unchunked_embed_resp.json()["detail"].lower()

    # Upload blank/scanned PDF, chunk (0 chunks), then embed -> graceful no_chunks status.
    blank_pdf = _build_pdf_bytes([None])
    blank_upload = client.post(
        "/api/v1/documents/upload",
        files={"file": ("blank.pdf", blank_pdf, "application/pdf")},
    )
    blank_id = blank_upload.json()["document_id"]
    assert client.post(f"/api/v1/documents/{blank_id}/chunk").json()["total_chunks"] == 0

    blank_embed = client.post(f"/api/v1/documents/{blank_id}/embed")
    assert blank_embed.status_code == 200
    assert blank_embed.json()["processing_status"] == "no_chunks"
    assert blank_embed.json()["total_chunks_processed"] == 0


@pytest.mark.real_model
@pytest.mark.skipif(
    os.getenv("KNOWLITH_RUN_REAL_MODEL_TESTS") != "1",
    reason="Set KNOWLITH_RUN_REAL_MODEL_TESTS=1 to run actual BAAI/bge-small-en-v1.5 inference.",
)
def test_real_bge_small_model_integration() -> None:
    """Optional integration test loading actual BAAI/bge-small-en-v1.5 via SentenceTransformers."""
    manager = EmbeddingModelManager(
        model_name="BAAI/bge-small-en-v1.5",
        device="cpu",
        expected_dimension=384,
    )
    service = EmbeddingService(
        model_manager=manager,
        batch_size=2,
        expected_dimension=384,
        normalize_embeddings=True,
    )

    vectors = service.generate_embeddings(
        [
            "Academic research synthesis requires accurate semantic retrieval.",
            "Vector normalization ensures cosine similarity aligns with dot product.",
        ]
    )

    assert len(vectors) == 2
    for vec in vectors:
        assert len(vec) == 384
        assert math.isclose(math.sqrt(sum(v * v for v in vec)), 1.0, abs_tol=1e-3)

    # Confirm second call reuses the already loaded model instance.
    first_model_ref = manager.get_model()
    _ = service.generate_embeddings(["Reuse check."])
    assert manager.get_model() is first_model_ref
    manager.unload()
