"""Pydantic schemas for text chunking requests and responses."""

from datetime import datetime
from pydantic import BaseModel, Field


class ChunkDocumentRequest(BaseModel):
    """Optional configuration overrides for chunking an extracted document."""

    chunk_size: int | None = Field(
        default=None,
        gt=0,
        le=8000,
        description="Target maximum tokens per chunk.",
    )
    chunk_overlap: int | None = Field(
        default=None,
        ge=0,
        le=4000,
        description="Target overlapping tokens carried between consecutive chunks.",
    )


class TextChunk(BaseModel):
    """A single metadata-preserving text chunk ready for downstream RAG phases."""

    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int = Field(..., ge=0)
    text: str
    token_count: int = Field(..., ge=1)
    start_page: int = Field(..., ge=1)
    end_page: int = Field(..., ge=1)
    source_pages: list[int] = Field(..., min_length=1)
    section: str | None = None
    created_at: datetime


class DocumentChunkingResponse(BaseModel):
    """Structured response returned after chunking an extracted document."""

    document_id: str
    filename: str
    chunk_size: int = Field(..., gt=0)
    chunk_overlap: int = Field(..., ge=0)
    total_chunks: int = Field(..., ge=0)
    chunks: list[TextChunk]
    message: str
