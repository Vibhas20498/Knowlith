"""Batch embedding generation service with validation and metadata preservation."""

from datetime import datetime, timezone
import math
import time
from typing import Any

from starlette.concurrency import run_in_threadpool

from app.models.chunk import DocumentChunkingResponse
from app.models.embedding import (
    DocumentEmbeddingResponse,
    EmbeddedChunk,
    EmbeddedChunkMetadata,
    EmbeddingProcessingStatus,
)
from app.services.embeddings.exceptions import EmbeddingValidationError
from app.services.embeddings.manager import EmbeddingModelManager


def _to_float_list(raw_vector: Any) -> list[float]:
    """Convert a numpy array, tensor, or iterable vector into standard Python floats."""
    if hasattr(raw_vector, "tolist"):
        raw_vector = raw_vector.tolist()
    return [float(value) for value in raw_vector]


class EmbeddingService:
    """Generates normalized, dimension-validated embeddings for document chunks.

    Why normalize_embeddings=True is used:
    Unit-length (L2-normalized) embeddings allow cosine similarity to be computed
    as a direct dot product, improving retrieval speed and ensuring similarity
    scores reflect semantic direction rather than text or magnitude artifacts.
    """

    def __init__(
        self,
        model_manager: EmbeddingModelManager,
        batch_size: int = 32,
        expected_dimension: int = 384,
        normalize_embeddings: bool = True,
    ) -> None:
        if batch_size <= 0:
            raise EmbeddingValidationError("batch_size must be greater than 0.")
        if expected_dimension <= 0:
            raise EmbeddingValidationError("expected_dimension must be greater than 0.")

        self.model_manager = model_manager
        self.batch_size = batch_size
        self.expected_dimension = expected_dimension
        self.normalize_embeddings = normalize_embeddings

    def validate_texts(self, texts: list[str]) -> list[str]:
        """Ensure all input texts are non-empty, non-whitespace strings."""
        if not isinstance(texts, list) or len(texts) == 0:
            raise EmbeddingValidationError(
                "Input texts must be a non-empty list of strings."
            )

        cleaned: list[str] = []
        for idx, item in enumerate(texts):
            if not isinstance(item, str):
                raise EmbeddingValidationError(
                    f"Input at index {idx} must be a string, got {type(item).__name__}."
                )
            if not item.strip():
                raise EmbeddingValidationError(
                    f"Input text at index {idx} is empty or contains only whitespace."
                )
            cleaned.append(item)

        return cleaned

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Validate inputs, encode in batches, and verify vector dimensions and norms."""
        validated_texts = self.validate_texts(texts)

        raw_vectors = self.model_manager.encode_batch(
            validated_texts,
            batch_size=self.batch_size,
            normalize_embeddings=self.normalize_embeddings,
        )

        vectors = [_to_float_list(vec) for vec in raw_vectors]
        if len(vectors) != len(validated_texts):
            raise EmbeddingValidationError(
                f"Expected {len(validated_texts)} embedding vector(s), received {len(vectors)}."
            )

        for idx, vec in enumerate(vectors):
            self._validate_vector(vec, idx)

        return vectors

    def _validate_vector(self, vector: list[float], index: int) -> None:
        """Verify vector dimensionality, finite numeric values, and L2 normalization."""
        if len(vector) != self.expected_dimension:
            raise EmbeddingValidationError(
                f"Embedding vector at index {index} has dimension {len(vector)}, "
                f"expected {self.expected_dimension}."
            )

        if not all(math.isfinite(val) for val in vector):
            raise EmbeddingValidationError(
                f"Embedding vector at index {index} contains non-finite values."
            )

        l2_norm = math.sqrt(sum(val * val for val in vector))
        if l2_norm <= 0.0:
            raise EmbeddingValidationError(
                f"Embedding vector at index {index} has zero magnitude."
            )

        if self.normalize_embeddings and abs(l2_norm - 1.0) > 1e-3:
            raise EmbeddingValidationError(
                f"Embedding vector at index {index} is not L2-normalized (norm={l2_norm:.6f})."
            )

    async def embed_document_chunks(
        self, chunking_result: DocumentChunkingResponse
    ) -> tuple[list[EmbeddedChunk], DocumentEmbeddingResponse]:
        """Generate embeddings for all chunks of a document without blocking the event loop."""
        start_time = time.perf_counter()
        chunks = chunking_result.chunks

        if not chunks:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            response = DocumentEmbeddingResponse(
                document_id=chunking_result.document_id,
                filename=chunking_result.filename,
                embedding_model=self.model_manager.model_name,
                model_version=self.model_manager.model_version,
                embedding_dimension=self.expected_dimension,
                normalized=self.normalize_embeddings,
                device=self.model_manager.device,
                batch_size=self.batch_size,
                total_chunks_processed=0,
                processing_status=EmbeddingProcessingStatus.NO_CHUNKS,
                processing_time_ms=elapsed_ms,
                message="No text chunks were available to embed.",
                sample_vector_preview=None,
                chunks=[],
            )
            return [], response

        texts = [chunk.text for chunk in chunks]
        vectors = await run_in_threadpool(self.generate_embeddings, texts)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        created_at = datetime.now(timezone.utc)

        embedded_records: list[EmbeddedChunk] = []
        chunk_summaries: list[EmbeddedChunkMetadata] = []

        for chunk, vector in zip(chunks, vectors, strict=True):
            common_fields = {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "filename": chunk.filename,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "token_count": chunk.token_count,
                "start_page": chunk.start_page,
                "end_page": chunk.end_page,
                "source_pages": chunk.source_pages,
                "section": chunk.section,
                "embedding_model": self.model_manager.model_name,
                "embedding_dimension": self.expected_dimension,
            }
            embedded_records.append(
                EmbeddedChunk(
                    **common_fields,
                    vector=vector,
                    created_at=created_at,
                )
            )
            chunk_summaries.append(EmbeddedChunkMetadata(**common_fields))

        preview = [round(val, 6) for val in vectors[0][:5]] if vectors else None

        response = DocumentEmbeddingResponse(
            document_id=chunking_result.document_id,
            filename=chunking_result.filename,
            embedding_model=self.model_manager.model_name,
            model_version=self.model_manager.model_version,
            embedding_dimension=self.expected_dimension,
            normalized=self.normalize_embeddings,
            device=self.model_manager.device,
            batch_size=self.batch_size,
            total_chunks_processed=len(embedded_records),
            processing_status=EmbeddingProcessingStatus.COMPLETED,
            processing_time_ms=elapsed_ms,
            message=(
                f"Generated {len(embedded_records)} normalized "
                f"{self.expected_dimension}-dimensional embedding(s) using {self.model_manager.model_name}."
            ),
            sample_vector_preview=preview,
            chunks=chunk_summaries,
        )
        return embedded_records, response
