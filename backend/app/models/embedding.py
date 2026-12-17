"""Pydantic schemas for vector embedding generation and responses."""

from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class EmbeddingProcessingStatus(str, Enum):
    """Overall status of document chunk embedding generation."""

    COMPLETED = "completed"
    NO_CHUNKS = "no_chunks"


class EmbeddedChunkMetadata(BaseModel):
    """Preserved chunk and model metadata exposed to API consumers without raw vectors."""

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
    embedding_model: str
    embedding_dimension: int = Field(..., gt=0)


class EmbeddedChunk(EmbeddedChunkMetadata):
    """Full embedded chunk record retained temporarily for downstream vector indexing."""

    vector: list[float] = Field(..., min_length=1)
    created_at: datetime


class DocumentEmbeddingResponse(BaseModel):
    """Structured API response returned after generating embeddings for a document."""

    document_id: str
    filename: str
    embedding_model: str
    model_version: str
    embedding_dimension: int = Field(..., gt=0)
    normalized: bool
    device: str
    batch_size: int = Field(..., gt=0)
    total_chunks_processed: int = Field(..., ge=0)
    processing_status: EmbeddingProcessingStatus
    processing_time_ms: float = Field(..., ge=0.0)
    message: str
    sample_vector_preview: list[float] | None = None
    chunks: list[EmbeddedChunkMetadata]
