"""Automated tests for the Phase 3 Text Chunking Engine and API."""

import re

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.documents import get_document_store
from app.main import app
from app.models.document import (
    DocumentExtractionResponse,
    DocumentMetadata,
    ExtractedPage,
    ExtractionStatus,
)
from app.services.chunking import TextChunkingService, count_tokens
from app.services.document_store import TemporaryDocumentStore

UPLOAD_URL = "/api/v1/documents/upload"


def _make_extracted_doc(
    pages_text: list[str],
    document_id: str = "doc-test-1",
    filename: str = "paper.pdf",
) -> DocumentExtractionResponse:
    """Build a DocumentExtractionResponse fixture from page text strings."""
    pages: list[ExtractedPage] = []
    for idx, text in enumerate(pages_text, start=1):
        stripped = text.strip()
        pages.append(
            ExtractedPage(
                page_number=idx,
                text=text,
                character_count=len(text),
                has_text=bool(stripped),
                note=None if stripped else "No text",
            )
        )

    return DocumentExtractionResponse(
        document_id=document_id,
        filename=filename,
        file_size=1024,
        metadata=DocumentMetadata(page_count=len(pages)),
        total_pages=len(pages),
        pages=pages,
        extraction_status=ExtractionStatus.COMPLETED,
        message="ok",
    )


def _normalize_words(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def _assert_no_text_loss(original_pages: list[str], chunk_texts: list[str]) -> None:
    """Verify every original non-whitespace token sequence appears in order across chunks.

    Also handles intentional overlap between consecutive chunks by verifying each
    original sentence/word stream is covered completely without skipped spans.
    """
    original_words = _normalize_words("\n".join(original_pages))
    if not original_words:
        assert chunk_texts == []
        return

    # Stitch chunks sequentially, stripping any maximal suffix/prefix word overlap.
    reconstructed: list[str] = _normalize_words(chunk_texts[0])
    for next_chunk in chunk_texts[1:]:
        next_words = _normalize_words(next_chunk)
        max_overlap = min(len(reconstructed), len(next_words))
        overlap_len = 0
        for k in range(max_overlap, 0, -1):
            if reconstructed[-k:] == next_words[:k]:
                overlap_len = k
                break
        reconstructed.extend(next_words[overlap_len:])

    assert reconstructed == original_words


def _build_pdf_bytes(pages_text: list[str]) -> bytes:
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
def client() -> TestClient:
    store = TemporaryDocumentStore(ttl_seconds=600, max_items=20)
    app.dependency_overrides.clear()
    app.dependency_overrides[get_document_store] = lambda: store
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_short_document_produces_single_chunk() -> None:
    """A short document smaller than chunk_size yields exactly one complete chunk."""
    doc = _make_extracted_doc(
        ["Knowlith turns academic PDFs into structured knowledge for synthesis."]
    )
    service = TextChunkingService(default_chunk_size=800, default_chunk_overlap=120)

    result = service.chunk_document(doc)

    assert result.total_chunks == 1
    chunk = result.chunks[0]
    assert chunk.document_id == "doc-test-1"
    assert chunk.filename == "paper.pdf"
    assert chunk.chunk_index == 0
    assert chunk.chunk_id
    assert chunk.start_page == 1
    assert chunk.end_page == 1
    assert chunk.source_pages == [1]
    assert chunk.section is None
    assert chunk.token_count == count_tokens(chunk.text)
    assert "structured knowledge" in chunk.text


def test_long_document_ordering_overlap_and_no_text_loss() -> None:
    """Long document splits into ordered, overlapping chunks with zero text loss."""
    sentences = [
        f"Sentence number {i} evaluates transformer retrieval accuracy across benchmarks."
        for i in range(1, 65)
    ]
    page_text = " ".join(sentences)
    doc = _make_extracted_doc([page_text])
    service = TextChunkingService(default_chunk_size=120, default_chunk_overlap=30)

    result = service.chunk_document(doc)

    assert result.total_chunks > 3
    assert [c.chunk_index for c in result.chunks] == list(range(result.total_chunks))
    assert len({c.chunk_id for c in result.chunks}) == result.total_chunks

    # Verify non-empty chunks within configured token bounds and overlapping boundaries.
    for idx, chunk in enumerate(result.chunks):
        assert chunk.text.strip() != ""
        assert 1 <= chunk.token_count <= 120
        if idx > 0:
            prev_words = _normalize_words(result.chunks[idx - 1].text)
            curr_words = _normalize_words(chunk.text)
            assert any(
                prev_words[-k:] == curr_words[:k]
                for k in range(1, min(len(prev_words), len(curr_words)) + 1)
            )

    _assert_no_text_loss([page_text], [c.text for c in result.chunks])


def test_multipage_document_preserves_cross_page_metadata() -> None:
    """Chunks spanning page boundaries accurately record start, end, and source_pages."""
    page1 = " ".join(
        f"Page one statement {i} discusses dataset curation." for i in range(1, 16)
    )
    page2 = " ".join(
        f"Page two statement {i} analyzes retrieval recall." for i in range(1, 16)
    )
    page3 = " ".join(
        f"Page three statement {i} summarizes conclusions." for i in range(1, 16)
    )
    doc = _make_extracted_doc([page1, page2, page3])
    service = TextChunkingService(default_chunk_size=110, default_chunk_overlap=25)

    result = service.chunk_document(doc)

    assert result.total_chunks >= 3
    all_pages_covered = sorted(
        {page for chunk in result.chunks for page in chunk.source_pages}
    )
    assert all_pages_covered == [1, 2, 3]

    # At least one chunk should span across a page boundary accurately.
    assert any(len(chunk.source_pages) >= 2 for chunk in result.chunks)
    for chunk in result.chunks:
        assert chunk.start_page == chunk.source_pages[0]
        assert chunk.end_page == chunk.source_pages[-1]
        assert chunk.source_pages == sorted(set(chunk.source_pages))

    _assert_no_text_loss([page1, page2, page3], [c.text for c in result.chunks])


def test_empty_and_whitespace_only_text_produces_no_chunks() -> None:
    """Empty or whitespace-only pages produce zero chunks and never create blank chunks."""
    service = TextChunkingService()

    empty_doc = _make_extracted_doc(["", ""])
    empty_result = service.chunk_document(empty_doc)
    assert empty_result.total_chunks == 0
    assert empty_result.chunks == []

    whitespace_doc = _make_extracted_doc(["   \n\t  ", "\n\n   "])
    ws_result = service.chunk_document(whitespace_doc)
    assert ws_result.total_chunks == 0
    assert ws_result.chunks == []


def test_research_paper_headings_detected_and_unknown_left_none() -> None:
    """Recognized academic headings populate section metadata; ambiguous lines stay None."""
    page_text = (
        "Some arbitrary subtitle line\n"
        + " ".join(
            f"Opening note {i} has no recognized heading." for i in range(1, 14)
        )
        + "\n\nAbstract\n"
        "We present Knowlith for structured research synthesis.\n\n"
        "1. Introduction\n"
        + " ".join(
            f"Introductory point {i} frames the problem." for i in range(1, 18)
        )
        + "\n\n2. Methodology\n"
        + " ".join(
            f"Methodological detail {i} explains chunking." for i in range(1, 18)
        )
        + "\n\n3. Conclusion\n"
        + "Final remarks summarize future work."
    )
    doc = _make_extracted_doc([page_text])
    service = TextChunkingService(default_chunk_size=90, default_chunk_overlap=15)

    result = service.chunk_document(doc)

    sections = [chunk.section for chunk in result.chunks]
    assert result.chunks[0].section is None
    assert "Abstract" in sections
    assert "Introduction" in sections
    assert "Methodology" in sections
    assert "Conclusion" in sections
    _assert_no_text_loss([page_text], [c.text for c in result.chunks])


def test_long_paragraph_without_short_breaks_splits_without_text_loss() -> None:
    """A single very long paragraph (including unpunctuated text) splits cleanly."""
    long_unpunctuated = " ".join(f"tokenword{i}" for i in range(1, 320))
    doc = _make_extracted_doc([long_unpunctuated])
    service = TextChunkingService(default_chunk_size=100, default_chunk_overlap=20)

    result = service.chunk_document(doc)

    assert result.total_chunks >= 4
    for chunk in result.chunks:
        assert 1 <= chunk.token_count <= 100
        assert chunk.text.strip() != ""

    _assert_no_text_loss([long_unpunctuated], [c.text for c in result.chunks])


def test_api_upload_then_chunk_endpoint_flow(client: TestClient) -> None:
    """Uploading a PDF and calling POST /api/v1/documents/{id}/chunk succeeds."""
    page1 = "Abstract\n" + " ".join(
        f"Research sentence {i} demonstrates citation-grounded retrieval."
        for i in range(1, 25)
    )
    page2 = "2. Methodology\n" + " ".join(
        f"Evaluation metric {i} measures faithfulness and recall."
        for i in range(1, 25)
    )
    pdf_bytes = _build_pdf_bytes([page1, page2])

    upload_resp = client.post(
        UPLOAD_URL,
        files={"file": ("study.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    doc_id = upload_resp.json()["document_id"]

    # Default chunking request (no body)
    default_chunk_resp = client.post(f"/api/v1/documents/{doc_id}/chunk")
    assert default_chunk_resp.status_code == 200
    default_data = default_chunk_resp.json()
    assert default_data["document_id"] == doc_id
    assert default_data["filename"] == "study.pdf"
    assert default_data["chunk_size"] == 800
    assert default_data["chunk_overlap"] == 120
    assert default_data["total_chunks"] >= 1

    # Custom chunking request (smaller chunk size to verify multi-chunk split)
    custom_chunk_resp = client.post(
        f"/api/v1/documents/{doc_id}/chunk",
        json={"chunk_size": 120, "chunk_overlap": 25},
    )
    assert custom_chunk_resp.status_code == 200
    custom_data = custom_chunk_resp.json()
    assert custom_data["total_chunks"] >= 3
    assert [c["chunk_index"] for c in custom_data["chunks"]] == list(
        range(custom_data["total_chunks"])
    )


def test_api_chunk_endpoint_error_cases(client: TestClient) -> None:
    """Unknown document IDs return 404 and invalid overlap returns 400."""
    missing_resp = client.post("/api/v1/documents/nonexistent-id/chunk")
    assert missing_resp.status_code == 404

    pdf_bytes = _build_pdf_bytes(["Short sample text for invalid chunk config test."])
    upload_resp = client.post(
        UPLOAD_URL,
        files={"file": ("sample.pdf", pdf_bytes, "application/pdf")},
    )
    doc_id = upload_resp.json()["document_id"]

    invalid_resp = client.post(
        f"/api/v1/documents/{doc_id}/chunk",
        json={"chunk_size": 100, "chunk_overlap": 150},
    )
    assert invalid_resp.status_code == 400
    assert "chunk_overlap" in invalid_resp.json()["detail"].lower()
