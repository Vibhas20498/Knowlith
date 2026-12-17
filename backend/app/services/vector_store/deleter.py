"""Document-scoped vector deletion service for Qdrant."""

from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue
from starlette.concurrency import run_in_threadpool

from app.models.vector_store import DeleteDocumentVectorsResponse
from app.services.vector_store.collection import QdrantCollectionManager
from app.services.vector_store.exceptions import (
    VectorStoreConnectionError,
    VectorStoreError,
    VectorValidationError,
)


class DocumentVectorDeleter:
    """Deletes all Qdrant vector points belonging to a specific document_id."""

    def __init__(self, collection_manager: QdrantCollectionManager) -> None:
        self.collection_manager = collection_manager

    def delete_document_vectors_sync(
        self, document_id: str
    ) -> DeleteDocumentVectorsResponse:
        """Count and remove all vectors associated with document_id."""
        cleaned_doc_id = (document_id or "").strip()
        if not cleaned_doc_id:
            raise VectorValidationError("document_id cannot be empty.")

        if not self.collection_manager.collection_exists():
            return DeleteDocumentVectorsResponse(
                document_id=cleaned_doc_id,
                collection_name=self.collection_manager.collection_name,
                deleted_count=0,
                status="not_found",
                message=(
                    f"Collection '{self.collection_manager.collection_name}' does not exist yet; "
                    "0 vector(s) deleted."
                ),
            )

        client = self.collection_manager.client_manager.get_client()
        doc_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=cleaned_doc_id),
                )
            ]
        )

        try:
            count_res = client.count(
                collection_name=self.collection_manager.collection_name,
                count_filter=doc_filter,
                exact=True,
            )
            matching_count = int(getattr(count_res, "count", 0))

            if matching_count == 0:
                return DeleteDocumentVectorsResponse(
                    document_id=cleaned_doc_id,
                    collection_name=self.collection_manager.collection_name,
                    deleted_count=0,
                    status="not_found",
                    message=f"No indexed vectors found for document '{cleaned_doc_id}'.",
                )

            client.delete(
                collection_name=self.collection_manager.collection_name,
                points_selector=FilterSelector(filter=doc_filter),
                wait=True,
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Failed to delete vectors for document '{cleaned_doc_id}': {exc}"
            ) from exc

        return DeleteDocumentVectorsResponse(
            document_id=cleaned_doc_id,
            collection_name=self.collection_manager.collection_name,
            deleted_count=matching_count,
            status="deleted",
            message=(
                f"Deleted {matching_count} vector point(s) for document '{cleaned_doc_id}' "
                f"from '{self.collection_manager.collection_name}'."
            ),
        )

    async def delete_document_vectors(
        self, document_id: str
    ) -> DeleteDocumentVectorsResponse:
        """Execute Qdrant vector deletion inside FastAPI's worker threadpool."""
        return await run_in_threadpool(self.delete_document_vectors_sync, document_id)
