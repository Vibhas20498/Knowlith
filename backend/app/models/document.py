"""Pydantic schemas for PDF upload and text extraction."""

from enum import Enum
from pydantic import BaseModel, Field


class ExtractionStatus(str, Enum):
    """Overall status of PDF text extraction."""

    COMPLETED = "completed"
    PARTIAL = "partial"
    NO_TEXT_EXTRACTED = "no_text_extracted"


class DocumentMetadata(BaseModel):
    """Extracted PDF document metadata."""

    title: str | None = None
    author: str | None = None
    subject: str | None = None
    page_count: int = Field(..., ge=1)


class ExtractedPage(BaseModel):
    """Extracted content and status for a single PDF page."""

    page_number: int = Field(..., ge=1)
    text: str
    character_count: int = Field(..., ge=0)
    has_text: bool
    note: str | None = None


class DocumentExtractionResponse(BaseModel):
    """Structured response returned after PDF upload and extraction."""

    document_id: str
    filename: str
    file_size: int = Field(..., ge=1)
    metadata: DocumentMetadata
    total_pages: int = Field(..., ge=1)
    pages: list[ExtractedPage]
    extraction_status: ExtractionStatus
    message: str
    warnings: list[str] = Field(default_factory=list)
