"""Synchronization and reconciliation across Qdrant dense and SQLite FTS5 indexes."""

from starlette.concurrency import run_in_threadpool

from app.models.embedding import EmbeddedChunk
from app.models.retrieval import IndexReconcileResponse
from app.models.vector_store import (
    DeleteDocumentVectorsResponse,
    IndexDocumentResponse,
)
from app.services.retrieval.bm25_store import BM25LexicalStore
from app.services.retrieval.exceptions import IndexSyncError
from app.services.vector_store import DocumentVectorDeleter, VectorIndexer


class DualIndexSynchronizer:
    """Keeps Qdrant vector storage and SQLite FTS5 lexical storage synchronized."""

    def __init__(
        self,
        vector_indexer: VectorIndexer,
        vector_deleter: DocumentVectorDeleter,
        lexical_store: BM25LexicalStore,
    ) -> None:
        self.vector_indexer = vector_indexer
        self.vector_deleter = vector_deleter
        self.lexical_store = lexical_store

    def index_document_sync(
        self, document_id: str, embedded_chunks: list[EmbeddedChunk]
    ) -> IndexDocumentResponse:
        """Index chunks into Qdrant and SQLite FTS5, flagging partial failures explicitly."""
        qdrant_res = self.vector_indexer.index_chunks_sync(document_id, embedded_chunks)
        if not embedded_chunks:
            return qdrant_res

        try:
            self.lexical_store.upsert_chunks(embedded_chunks)
        except Exception as exc:
            raise IndexSyncError(
                f"Indexed {qdrant_res.indexed_chunks} chunk(s) into Qdrant, but updating the "
                f"BM25 lexical index failed: {exc}. Run POST /api/v1/retrieval/reconcile to repair sync."
            ) from exc

        return IndexDocumentResponse(
            document_id=qdrant_res.document_id,
            collection_name=qdrant_res.collection_name,
            embedding_model=qdrant_res.embedding_model,
            embedding_dimension=qdrant_res.embedding_dimension,
            total_chunks=qdrant_res.total_chunks,
            indexed_chunks=qdrant_res.indexed_chunks,
            failed_chunks=qdrant_res.failed_chunks,
            processing_time_ms=qdrant_res.processing_time_ms,
            status=qdrant_res.status,
            message=(
                f"Indexed {qdrant_res.indexed_chunks} chunk(s) into Qdrant "
                f"('{qdrant_res.collection_name}') and SQLite FTS5 lexical index."
            ),
        )

    async def index_document(
        self, document_id: str, embedded_chunks: list[EmbeddedChunk]
    ) -> IndexDocumentResponse:
        """Execute synchronized dual-index upsert in worker threadpool."""
        return await run_in_threadpool(
            self.index_document_sync, document_id, embedded_chunks
        )

    def delete_document_sync(self, document_id: str) -> DeleteDocumentVectorsResponse:
        """Delete a document from both Qdrant and SQLite FTS5 without silent partial success."""
        qdrant_res = self.vector_deleter.delete_document_vectors_sync(document_id)

        try:
            lexical_deleted = self.lexical_store.delete_document(document_id)
        except Exception as exc:
            raise IndexSyncError(
                f"Deleted {qdrant_res.deleted_count} Qdrant vector(s) for '{document_id}', "
                f"but deleting from BM25 lexical store failed: {exc}. "
                "Run POST /api/v1/retrieval/reconcile to repair sync."
            ) from exc

        total_removed = max(qdrant_res.deleted_count, lexical_deleted)
        status = "deleted" if total_removed > 0 else "not_found"
        return DeleteDocumentVectorsResponse(
            document_id=qdrant_res.document_id,
            collection_name=qdrant_res.collection_name,
            deleted_count=qdrant_res.deleted_count,
            status=status,
            message=(
                f"Deleted {qdrant_res.deleted_count} Qdrant vector(s) and "
                f"{lexical_deleted} BM25 lexical chunk(s) for document '{document_id}'."
            ),
        )

    async def delete_document(self, document_id: str) -> DeleteDocumentVectorsResponse:
        """Execute synchronized dual-index deletion in worker threadpool."""
        return await run_in_threadpool(self.delete_document_sync, document_id)

    def reconcile_from_qdrant_sync(self) -> IndexReconcileResponse:
        """Rebuild/repair the SQLite FTS5 lexical index using Qdrant as source of truth."""
        collection_mgr = self.vector_indexer.collection_manager
        before_ids = self.lexical_store.list_chunk_ids()
        lexical_before = len(before_ids)

        if not collection_mgr.collection_exists():
            removed = self.lexical_store.delete_by_chunk_ids(list(before_ids))
            after_count = self.lexical_store.count_chunks()
            return IndexReconcileResponse(
                qdrant_points=0,
                lexical_chunks_before=lexical_before,
                lexical_chunks_after=after_count,
                added_or_updated=0,
                removed_orphans=removed,
                in_sync=after_count == 0,
                message="Qdrant collection does not exist yet; cleared any orphan lexical entries.",
            )

        client = collection_mgr.client_manager.get_client()
        qdrant_records: list[dict] = []
        qdrant_chunk_ids: set[str] = set()
        next_offset = None

        while True:
            points, next_offset = client.scroll(
                collection_name=collection_mgr.collection_name,
                limit=256,
                offset=next_offset,
                with_payload=True,
                with_vectors=False,
            )
            for pt in points:
                payload = getattr(pt, "payload", None) or {}
                chunk_id = str(payload.get("chunk_id", "")).strip()
                if not chunk_id:
                    continue
                qdrant_chunk_ids.add(chunk_id)
                qdrant_records.append(payload)
            if next_offset is None or not points:
                break

        orphan_ids = sorted(before_ids - qdrant_chunk_ids)
        removed_orphans = self.lexical_store.delete_by_chunk_ids(orphan_ids)
        added_or_updated = self.lexical_store.upsert_records(qdrant_records)
        lexical_after = self.lexical_store.count_chunks()
        qdrant_count = len(qdrant_chunk_ids)

        return IndexReconcileResponse(
            qdrant_points=qdrant_count,
            lexical_chunks_before=lexical_before,
            lexical_chunks_after=lexical_after,
            added_or_updated=added_or_updated,
            removed_orphans=removed_orphans,
            in_sync=lexical_after == qdrant_count,
            message=(
                f"Reconciled lexical index against Qdrant ({qdrant_count} points): "
                f"upserted {added_or_updated}, removed {removed_orphans} orphan(s)."
            ),
        )

    async def reconcile_from_qdrant(self) -> IndexReconcileResponse:
        """Execute Qdrant-to-SQLite reconciliation inside worker threadpool."""
        return await run_in_threadpool(self.reconcile_from_qdrant_sync)
