"""Semantic similarity search service over indexed Qdrant research passages."""

import time
from typing import Any

from qdrant_client.models import FieldCondition, Filter, MatchValue
from starlette.concurrency import run_in_threadpool

from app.models.vector_store import SearchResultItem, SemanticSearchResponse
from app.services.embeddings import EmbeddingService
from app.services.vector_store.collection import QdrantCollectionManager
from app.services.vector_store.exceptions import (
    CollectionConfigError,
    VectorStoreConnectionError,
    VectorStoreError,
    VectorValidationError,
)


class SemanticSearchService:
    """Embeds natural-language queries with the configured model and queries Qdrant."""

    def __init__(
        self,
        collection_manager: QdrantCollectionManager,
        embedding_service: EmbeddingService,
    ) -> None:
        if embedding_service.expected_dimension != collection_manager.vector_dimension:
            raise CollectionConfigError(
                f"Embedding dimension ({embedding_service.expected_dimension}) does not match "
                f"collection dimension ({collection_manager.vector_dimension})."
            )
        self.collection_manager = collection_manager
        self.embedding_service = embedding_service

    def search_sync(
        self,
        query: str,
        top_k: int = 5,
        document_id: str | None = None,
    ) -> SemanticSearchResponse:
        """Validate query, embed with BAAI/bge-small-en-v1.5, and search Qdrant."""
        start_time = time.perf_counter()

        cleaned_query = (query or "").strip()
        if not cleaned_query:
            raise VectorValidationError("Search query cannot be empty or whitespace.")
        if top_k < 1 or top_k > 50:
            raise VectorValidationError("top_k must be between 1 and 50.")

        cleaned_doc_id = document_id.strip() if isinstance(document_id, str) and document_id.strip() else None

        if not self.collection_manager.collection_exists():
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return SemanticSearchResponse(
                query=cleaned_query,
                top_k=top_k,
                document_id_filter=cleaned_doc_id,
                collection_name=self.collection_manager.collection_name,
                embedding_model=self.embedding_service.model_manager.model_name,
                total_results=0,
                processing_time_ms=elapsed_ms,
                results=[],
                message=(
                    f"Collection '{self.collection_manager.collection_name}' has not been "
                    "created yet. Index a document before searching."
                ),
            )

        client = self.collection_manager.client_manager.get_client()
        self.collection_manager._validate_existing_collection(client)

        query_vector = self.embedding_service.generate_embeddings([cleaned_query])[0]

        query_filter = None
        if cleaned_doc_id is not None:
            query_filter = Filter(
                must=[
                    FieldCondition(
                        key="document_id",
                        match=MatchValue(value=cleaned_doc_id),
                    )
                ]
            )

        raw_points = self._execute_query(client, query_vector, query_filter, top_k)
        results = [self._to_result_item(point) for point in raw_points]
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

        if not results:
            msg = (
                "No matching passages found in the vector database"
                + (f" for document '{cleaned_doc_id}'." if cleaned_doc_id else ".")
            )
        else:
            msg = f"Found {len(results)} semantically similar passage(s)."

        return SemanticSearchResponse(
            query=cleaned_query,
            top_k=top_k,
            document_id_filter=cleaned_doc_id,
            collection_name=self.collection_manager.collection_name,
            embedding_model=self.embedding_service.model_manager.model_name,
            total_results=len(results),
            processing_time_ms=elapsed_ms,
            results=results,
            message=msg,
        )

    def _execute_query(
        self,
        client: Any,
        query_vector: list[float],
        query_filter: Filter | None,
        top_k: int,
    ) -> list[Any]:
        """Call Qdrant query_points (or fallback search) without returning vectors."""
        try:
            query_points_fn = getattr(client, "query_points", None)
            if callable(query_points_fn):
                response = query_points_fn(
                    collection_name=self.collection_manager.collection_name,
                    query=query_vector,
                    query_filter=query_filter,
                    limit=top_k,
                    with_payload=True,
                    with_vectors=False,
                )
                return list(getattr(response, "points", []))

            return list(
                client.search(
                    collection_name=self.collection_manager.collection_name,
                    query_vector=query_vector,
                    query_filter=query_filter,
                    limit=top_k,
                    with_payload=True,
                    with_vectors=False,
                )
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Qdrant semantic search failed: {exc}"
            ) from exc

    @staticmethod
    def _to_result_item(point: Any) -> SearchResultItem:
        """Map a scored Qdrant point into a vector-free SearchResultItem."""
        payload = getattr(point, "payload", None) or {}
        source_pages = payload.get("source_pages") or [payload.get("start_page", 1)]
        return SearchResultItem(
            chunk_id=str(payload.get("chunk_id", "")),
            document_id=str(payload.get("document_id", "")),
            filename=str(payload.get("filename", "")),
            text=str(payload.get("text", "")),
            score=round(float(getattr(point, "score", 0.0)), 6),
            section=payload.get("section"),
            start_page=int(payload.get("start_page", source_pages[0])),
            end_page=int(payload.get("end_page", source_pages[-1])),
            source_pages=[int(p) for p in source_pages],
        )

    async def search(
        self,
        query: str,
        top_k: int = 5,
        document_id: str | None = None,
    ) -> SemanticSearchResponse:
        """Run semantic search inside FastAPI's worker threadpool."""
        return await run_in_threadpool(self.search_sync, query, top_k, document_id)
