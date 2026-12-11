"""Tests for PDF upload and text extraction endpoint."""

from pathlib import Path
import tempfile

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints.documents import get_pdf_processor
from app.main import app
from app.services.pdf_processor import PDFProcessorService

UPLOAD_URL = "/api/v1/documents/upload"


def _build_pdf_bytes(
    pages_text: list[str | None],
    metadata: dict[str, str] | None = None,
    encrypt_password: str | None = None,
) -> bytes:
    """Create an in-memory PDF document using PyMuPDF for testing."""
    doc = pymupdf.open()
    try:
        if metadata:
            doc.set_metadata(metadata)

        for text in pages_text:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text, fontsize=12)

        if encrypt_password:
            return doc.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256,
                owner_pw=encrypt_password,
                user_pw=encrypt_password,
            )
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture()
def client() -> TestClient:
    """Return a FastAPI TestClient instance."""
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_endpoints_remain_operational(client: TestClient) -> None:
    """Existing /health and /api/v1/health endpoints continue returning 200."""
    for path in ("/health", "/api/v1/health"):
        resp = client.get(path)
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


def test_successful_single_page_pdf_upload(client: TestClient) -> None:
    """Uploading a valid single-page PDF extracts metadata and page text."""
    pdf_bytes = _build_pdf_bytes(
        pages_text=["Knowlith Phase 2 Test Abstract"],
        metadata={
            "title": "Research Synthesis Foundations",
            "author": "Ada Lovelace",
            "subject": "Information Retrieval",
        },
    )

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("paper.pdf", pdf_bytes, "application/pdf")},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["document_id"]
    assert data["filename"] == "paper.pdf"
    assert data["file_size"] == len(pdf_bytes)
    assert data["total_pages"] == 1
    assert data["extraction_status"] == "completed"
    assert data["metadata"] == {
        "title": "Research Synthesis Foundations",
        "author": "Ada Lovelace",
        "subject": "Information Retrieval",
        "page_count": 1,
    }
    assert len(data["pages"]) == 1
    assert data["pages"][0]["page_number"] == 1
    assert "Knowlith Phase 2 Test Abstract" in data["pages"][0]["text"]
    assert data["pages"][0]["has_text"] is True
    assert data["pages"][0]["note"] is None


def test_multipage_pdf_extraction_and_page_number_preservation(client: TestClient) -> None:
    """Multi-page PDF preserves 1-based page ordering and distinct page content."""
    expected_pages = [
        "Introduction section on page one",
        "Methodology details on page two",
        "Conclusion summary on page three",
    ]
    pdf_bytes = _build_pdf_bytes(pages_text=expected_pages)

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("multipage.pdf", pdf_bytes, "application/pdf")},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["total_pages"] == 3
    assert data["extraction_status"] == "completed"
    assert [p["page_number"] for p in data["pages"]] == [1, 2, 3]
    for idx, expected_text in enumerate(expected_pages):
        assert expected_text in data["pages"][idx]["text"]
        assert data["pages"][idx]["has_text"] is True


def test_invalid_file_extension_rejected(client: TestClient) -> None:
    """Non-PDF extensions such as .txt are rejected with a clear message."""
    resp = client.post(
        UPLOAD_URL,
        files={"file": ("notes.txt", b"plain text notes", "text/plain")},
    )

    assert resp.status_code == 400
    assert "pdf" in resp.json()["detail"].lower()


def test_disguised_non_pdf_with_pdf_extension_rejected(client: TestClient) -> None:
    """Non-PDF content renamed with a .pdf extension is rejected by content check."""
    resp = client.post(
        UPLOAD_URL,
        files={"file": ("fake.pdf", b"This is plain text pretending to be PDF.", "application/pdf")},
    )

    assert resp.status_code == 400
    assert "valid pdf" in resp.json()["detail"].lower()


def test_empty_pdf_rejected(client: TestClient) -> None:
    """Zero-byte PDF files are rejected."""
    resp = client.post(
        UPLOAD_URL,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )

    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"].lower()


def test_corrupted_pdf_rejected(client: TestClient) -> None:
    """Files with a PDF header but corrupted structure are rejected cleanly."""
    corrupted_bytes = b"%PDF-1.7\n1 0 obj\n<< /Broken /Structure\n%%EOF"

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("corrupted.pdf", corrupted_bytes, "application/pdf")},
    )

    assert resp.status_code == 400
    assert "corrupted" in resp.json()["detail"].lower()


def test_encrypted_pdf_rejected(client: TestClient) -> None:
    """Password-protected PDFs are rejected with a clear message."""
    encrypted_bytes = _build_pdf_bytes(
        pages_text=["Secret content"],
        encrypt_password="test-password",
    )

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("locked.pdf", encrypted_bytes, "application/pdf")},
    )

    assert resp.status_code == 400
    assert "encrypted" in resp.json()["detail"].lower()


def test_oversized_file_rejected(client: TestClient) -> None:
    """Files exceeding the configured size limit return HTTP 413."""
    app.dependency_overrides[get_pdf_processor] = lambda: PDFProcessorService(
        max_upload_size_mb=1
    )
    oversized_payload = b"%PDF-1.4\n" + (b"0" * (1024 * 1024 + 128))

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("large.pdf", oversized_payload, "application/pdf")},
    )

    assert resp.status_code == 413
    assert "maximum allowed size" in resp.json()["detail"].lower()


def test_pdf_with_no_extractable_text_reports_ocr_unsupported(client: TestClient) -> None:
    """Scanned/blank PDFs do not fabricate text and report OCR is not supported."""
    blank_pdf = _build_pdf_bytes(pages_text=[None, None])

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("scanned.pdf", blank_pdf, "application/pdf")},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["total_pages"] == 2
    assert data["extraction_status"] == "no_text_extracted"
    assert "ocr" in data["message"].lower()
    assert len(data["warnings"]) == 1
    for page in data["pages"]:
        assert page["text"] == ""
        assert page["character_count"] == 0
        assert page["has_text"] is False
        assert "ocr" in page["note"].lower()


def test_pdf_with_mixed_text_and_blank_pages(client: TestClient) -> None:
    """Mixed PDFs report partial extraction and flag pages without text."""
    mixed_pdf = _build_pdf_bytes(pages_text=["Readable page one", None])

    resp = client.post(
        UPLOAD_URL,
        files={"file": ("mixed.pdf", mixed_pdf, "application/pdf")},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["extraction_status"] == "partial"
    assert data["pages"][0]["has_text"] is True
    assert "Readable page one" in data["pages"][0]["text"]
    assert data["pages"][1]["has_text"] is False
    assert "ocr" in data["pages"][1]["note"].lower()


def test_temporary_files_are_cleaned_up(client: TestClient) -> None:
    """Temporary files created during processing are deleted after request completion."""
    temp_dir = Path(tempfile.gettempdir())
    before = set(temp_dir.glob("knowlith_*.pdf"))

    valid_pdf = _build_pdf_bytes(pages_text=["Cleanup verification"])
    resp_ok = client.post(
        UPLOAD_URL,
        files={"file": ("cleanup.pdf", valid_pdf, "application/pdf")},
    )
    assert resp_ok.status_code == 200

    resp_bad = client.post(
        UPLOAD_URL,
        files={"file": ("bad.pdf", b"not a pdf", "application/pdf")},
    )
    assert resp_bad.status_code == 400

    after = set(temp_dir.glob("knowlith_*.pdf"))
    assert after == before
