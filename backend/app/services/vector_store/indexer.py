"""Batch vector indexing service with deterministic UUIDs and metadata validation."""

import math
import time
import uuid

from qdrant_client.models import PointStruct
from starlette.concurrency import run_in_threadpool

from app.models.embedding import EmbeddedChunk
from app.models.vector_store import IndexDocumentResponse
from app.services.vector_store.collection import QdrantCollectionManager
from app.services.vector_store.exceptions import (
    VectorStoreConnectionError,
    VectorStoreError,
    VectorValidationError,
)


def build_deterministic_point_id(document_id: str, chunk_id: str) -> str:
    """Generate a deterministic UUIDv5 so re-indexing updates the same Qdrant point."""
    if not document_id or not chunk_id:
        raise VectorValidationError(
            "Both document_id and chunk_id are required to build a deterministic point ID."
        )
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"knowlith:{document_id}:{chunk_id}"))


class VectorIndexer:
    """Validates and batch-upserts embedded chunks into Qdrant."""

    def __init__(
        self,
        collection_manager: QdrantCollectionManager,
        expected_model_name: str = "BAAI/bge-small-en-v1.5",
        expected_dimension: int = 384,
        batch_size: int = 64,
    ) -> None:
        if batch_size <= 0:
            raise VectorValidationError("batch_size must be greater than 0.")
        if expected_dimension <= 0:
            raise VectorValidationError("expected_dimension must be greater than 0.")

        self.collection_manager = collection_manager
        self.expected_model_name = expected_model_name
        self.expected_dimension = expected_dimension
        self.batch_size = batch_size

    def validate_embedded_chunk(self, chunk: EmbeddedChunk, document_id: str) -> None:
        """Verify chunk metadata, vector dimension, finite values, and alignment."""
        if chunk.document_id != document_id:
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' belongs to document '{chunk.document_id}', "
                f"not '{document_id}'."
            )
        if not chunk.chunk_id or not chunk.chunk_id.strip():
            raise VectorValidationError("Chunk is missing chunk_id.")
        if not chunk.text or not chunk.text.strip():
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' has empty text and cannot be indexed."
            )
        if not chunk.source_pages:
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' is missing source_pages provenance."
            )
        if chunk.embedding_model != self.expected_model_name:
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' uses model '{chunk.embedding_model}', "
                f"expected '{self.expected_model_name}'."
            )
        if chunk.embedding_dimension != self.expected_dimension:
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' metadata reports dimension {chunk.embedding_dimension}, "
                f"expected {self.expected_dimension}."
            )
        if len(chunk.vector) != self.expected_dimension:
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' vector has dimension {len(chunk.vector)}, "
                f"expected {self.expected_dimension}."
            )
        if not all(math.isfinite(val) for val in chunk.vector):
            raise VectorValidationError(
                f"Chunk '{chunk.chunk_id}' contains non-finite numerical values."
            )

    def _build_point(self, chunk: EmbeddedChunk) -> PointStruct:
        """Convert an EmbeddedChunk into a Qdrant PointStruct with full payload."""
        point_id = build_deterministic_point_id(chunk.document_id, chunk.chunk_id)
        payload = {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "filename": chunk.filename,
            "chunk_index": chunk.chunk_index,
            "text": chunk.text,
            "token_count": chunk.token_count,
            "start_page": chunk.start_page,
            "end_page": chunk.end_page,
            "source_pages": list(chunk.source_pages),
            "section": chunk.section,
            "embedding_model": chunk.embedding_model,
            "embedding_dimension": chunk.embedding_dimension,
        }
        return PointStruct(
            id=point_id,
            vector=chunk.vector,
            payload=payload,
        )

    def index_chunks_sync(
        self, document_id: str, embedded_chunks: list[EmbeddedChunk]
    ) -> IndexDocumentResponse:
        """Validate and upsert embedded chunks into Qdrant in batches."""
        start_time = time.perf_counter()
        total_chunks = len(embedded_chunks)

        if total_chunks == 0:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return IndexDocumentResponse(
                document_id=document_id,
                collection_name=self.collection_manager.collection_name,
                embedding_model=self.expected_model_name,
                embedding_dimension=self.expected_dimension,
                total_chunks=0,
                indexed_chunks=0,
                failed_chunks=0,
                processing_time_ms=elapsed_ms,
                status="no_chunks",
                message="No embedded chunks were available to index.",
            )

        for chunk in embedded_chunks:
            self.validate_embedded_chunk(chunk, document_id)

        self.collection_manager.ensure_collection()
        client = self.collection_manager.client_manager.get_client()

        indexed_chunks = 0
        for offset in range(0, total_chunks, self.batch_size):
            batch_chunks = embedded_chunks[offset : offset + self.batch_size]
            batch_points = [self._build_point(chunk) for chunk in batch_chunks]
            try:
                client.upsert(
                    collection_name=self.collection_manager.collection_name,
                    points=batch_points,
                    wait=True,
                )
            except VectorStoreError:
                raise
            except Exception as exc:
                raise VectorStoreConnectionError(
                    f"Failed to upsert batch into Qdrant collection "
                    f"'{self.collection_manager.collection_name}': {exc}"
                ) from exc
            indexed_chunks += len(batch_points)

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return IndexDocumentResponse(
            document_id=document_id,
            collection_name=self.collection_manager.collection_name,
            embedding_model=self.expected_model_name,
            embedding_dimension=self.expected_dimension,
            total_chunks=total_chunks,
            indexed_chunks=indexed_chunks,
            failed_chunks=total_chunks - indexed_chunks,
            processing_time_ms=elapsed_ms,
            status="indexed",
            message=(
                f"Indexed {indexed_chunks} chunk vector(s) into "
                f"'{self.collection_manager.collection_name}'."
            ),
        )

    async def index_chunks(
        self, document_id: str, embedded_chunks: list[EmbeddedChunk]
    ) -> IndexDocumentResponse:
        """Run Qdrant indexing inside a worker threadpool."""
        return await run_in_threadpool(
            self.index_chunks_sync, document_id, embedded_chunks
        )
