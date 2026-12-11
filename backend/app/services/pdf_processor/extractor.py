"""Modular PDF validation and page-by-page text extraction service."""

from pathlib import Path
import tempfile
import uuid

import pymupdf
from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from app.models.document import (
    DocumentExtractionResponse,
    DocumentMetadata,
    ExtractedPage,
    ExtractionStatus,
)
from app.services.pdf_processor.exceptions import (
    PDFProcessorError,
    PDFTooLargeError,
    PDFValidationError,
)

CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MB streaming chunks
PDF_MAGIC_PREFIX = b"%PDF-"
ALLOWED_CONTENT_TYPES = frozenset(
    {
        "",
        "application/pdf",
        "application/x-pdf",
        "application/acrobat",
        "applications/vnd.pdf",
        "text/pdf",
        "text/x-pdf",
        "application/octet-stream",
    }
)
OCR_UNSUPPORTED_PAGE_NOTE = (
    "No extractable text found on this page. "
    "Scanned or image-based PDFs require OCR, which is not yet supported."
)


def _clean_metadata_value(value: object) -> str | None:
    """Normalize PDF metadata strings, returning None when empty."""
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned if cleaned else None


class PDFProcessorService:
    """Validates uploaded PDFs and extracts page-level text and metadata."""

    def __init__(self, max_upload_size_mb: int = 20) -> None:
        self.max_upload_size_mb = max_upload_size_mb
        self.max_upload_size_bytes = max_upload_size_mb * 1024 * 1024

    def validate_upload_metadata(self, filename: str | None, content_type: str | None) -> str:
        """Validate basic filename, extension, and MIME metadata before reading."""
        safe_name = Path(filename or "").name.strip()
        if not safe_name:
            raise PDFValidationError("No file was provided or filename is missing.")

        if Path(safe_name).suffix.lower() != ".pdf":
            raise PDFValidationError(
                "Unsupported file extension. Only .pdf files are accepted."
            )

        normalized_type = (content_type or "").split(";")[0].strip().lower()
        if normalized_type not in ALLOWED_CONTENT_TYPES:
            raise PDFValidationError(
                f"Unsupported media type '{normalized_type}'. Only PDF documents are accepted."
            )

        return safe_name

    async def process_upload(self, upload_file: UploadFile) -> DocumentExtractionResponse:
        """Stream an uploaded PDF to a safe temp file, validate, extract, and clean up."""
        safe_filename = self.validate_upload_metadata(
            upload_file.filename, upload_file.content_type
        )

        temp_path: Path | None = None
        total_bytes = 0

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", suffix=".pdf", prefix="knowlith_", delete=False
            ) as tmp:
                temp_path = Path(tmp.name)

                while True:
                    chunk = await upload_file.read(CHUNK_SIZE_BYTES)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > self.max_upload_size_bytes:
                        raise PDFTooLargeError(self.max_upload_size_mb)
                    tmp.write(chunk)

            if total_bytes == 0:
                raise PDFValidationError("The uploaded PDF file is empty (0 bytes).")

            return await run_in_threadpool(
                self._extract_from_path,
                temp_path,
                safe_filename,
                total_bytes,
            )
        finally:
            await upload_file.close()
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def _validate_pdf_signature(self, file_path: Path) -> None:
        """Verify the file starts with a valid PDF header within the first 1024 bytes."""
        with file_path.open("rb") as handle:
            header = handle.read(1024)

        if PDF_MAGIC_PREFIX not in header:
            raise PDFValidationError(
                "Invalid file content. The file does not appear to be a valid PDF document."
            )

    def _extract_from_path(
        self, file_path: Path, filename: str, file_size: int
    ) -> DocumentExtractionResponse:
        """Open a validated PDF with PyMuPDF and extract metadata and page text."""
        self._validate_pdf_signature(file_path)

        doc: pymupdf.Document | None = None
        try:
            # Read bytes after streaming/signature checks and pass stream= so
            # PyMuPDF never holds an OS file lock on Windows if parsing fails.
            pdf_bytes = file_path.read_bytes()
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except (pymupdf.FileDataError, RuntimeError, ValueError) as exc:
            raise PDFValidationError(
                "The uploaded PDF is corrupted or cannot be parsed."
            ) from exc

        try:
            if doc.needs_pass or doc.is_encrypted:
                raise PDFValidationError(
                    "Encrypted or password-protected PDFs are not supported."
                )

            page_count = doc.page_count
            if page_count <= 0:
                raise PDFValidationError("The uploaded PDF contains no pages.")

            raw_meta = doc.metadata or {}
            metadata = DocumentMetadata(
                title=_clean_metadata_value(raw_meta.get("title")),
                author=_clean_metadata_value(raw_meta.get("author")),
                subject=_clean_metadata_value(raw_meta.get("subject")),
                page_count=page_count,
            )

            pages: list[ExtractedPage] = []
            pages_without_text: list[int] = []

            for index in range(page_count):
                page_number = index + 1
                page = doc.load_page(index)
                # Static text extraction only; never executes embedded scripts.
                extracted_text = page.get_text("text", sort=True).strip()
                has_text = bool(extracted_text)

                if not has_text:
                    pages_without_text.append(page_number)

                pages.append(
                    ExtractedPage(
                        page_number=page_number,
                        text=extracted_text,
                        character_count=len(extracted_text),
                        has_text=has_text,
                        note=None if has_text else OCR_UNSUPPORTED_PAGE_NOTE,
                    )
                )

            status, message, warnings = self._build_status_summary(
                page_count=page_count,
                pages_without_text=pages_without_text,
            )

            return DocumentExtractionResponse(
                document_id=str(uuid.uuid4()),
                filename=filename,
                file_size=file_size,
                metadata=metadata,
                total_pages=page_count,
                pages=pages,
                extraction_status=status,
                message=message,
                warnings=warnings,
            )
        except PDFProcessorError:
            raise
        except Exception as exc:
            raise PDFProcessorError(
                "An unexpected error occurred while extracting text from the PDF.",
                status_code=400,
            ) from exc
        finally:
            if doc is not None:
                doc.close()

    def _build_status_summary(
        self, page_count: int, pages_without_text: list[int]
    ) -> tuple[ExtractionStatus, str, list[str]]:
        """Compute extraction status, summary message, and OCR warnings."""
        if not pages_without_text:
            return (
                ExtractionStatus.COMPLETED,
                f"Successfully extracted text from all {page_count} page(s).",
                [],
            )

        if len(pages_without_text) == page_count:
            warning = (
                "No extractable text was found on any page. "
                "This PDF may be scanned or image-based; OCR is not yet supported."
            )
            return (
                ExtractionStatus.NO_TEXT_EXTRACTED,
                warning,
                [warning],
            )

        pages_with_text = page_count - len(pages_without_text)
        page_list = ", ".join(str(num) for num in pages_without_text)
        warning = (
            f"Pages without extractable text: {page_list}. "
            "OCR for scanned pages is not yet supported."
        )
        return (
            ExtractionStatus.PARTIAL,
            (
                f"Extracted text from {pages_with_text} of {page_count} page(s). "
                "Some pages had no extractable text (OCR is not yet supported)."
            ),
            [warning],
        )
