"""Dense vector retrieval stage backed by Qdrant and BAAI/bge-small-en-v1.5."""

from dataclasses import dataclass
from typing import Any

from qdrant_client.models import FieldCondition, Filter, MatchValue, Range

from app.models.retrieval import RetrievalFilters
from app.services.embeddings import EmbeddingService
from app.services.retrieval.exceptions import RetrievalValidationError
from app.services.vector_store import (
    CollectionConfigError,
    QdrantCollectionManager,
    VectorStoreConnectionError,
    VectorStoreError,
)


@dataclass(frozen=True)
class DenseCandidate:
    """Single dense retrieval candidate with score, rank, and full provenance."""

    chunk_id: str
    document_id: str
    filename: str
    chunk_index: int
    text: str
    token_count: int
    start_page: int
    end_page: int
    source_pages: list[int]
    section: str | None
    dense_rank: int
    dense_score: float


class DenseRetriever:
    """Retrieves top-K semantically similar chunks from Qdrant with metadata filters."""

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

    def retrieve(
        self,
        query: str,
        top_k: int = 20,
        filters: RetrievalFilters | None = None,
    ) -> list[DenseCandidate]:
        """Embed query using the shared model and retrieve ranked Qdrant candidates."""
        cleaned_query = (query or "").strip()
        if not cleaned_query:
            raise RetrievalValidationError("Search query cannot be empty or whitespace.")
        if top_k < 1 or top_k > 100:
            raise RetrievalValidationError("top_k must be between 1 and 100.")

        if not self.collection_manager.collection_exists():
            return []

        client = self.collection_manager.client_manager.get_client()
        self.collection_manager._validate_existing_collection(client)

        query_vector = self.embedding_service.generate_embeddings([cleaned_query])[0]
        qdrant_filter = self._build_qdrant_filter(filters)

        # Widen fetch window when case-insensitive section/filename filters are applied
        # post-query so Qdrant's exact MatchValue does not drop casing variants.
        needs_post_filter = bool(
            filters
            and (
                (filters.section and filters.section.strip())
                or (filters.filename and filters.filename.strip())
            )
        )
        fetch_limit = min(200, max(top_k * 4, 40)) if needs_post_filter else top_k

        raw_points = self._query_qdrant(client, query_vector, qdrant_filter, fetch_limit)

        candidates: list[DenseCandidate] = []
        for point in raw_points:
            payload = getattr(point, "payload", None) or {}
            if not self._matches_post_filters(payload, filters):
                continue

            source_pages = payload.get("source_pages") or [payload.get("start_page", 1)]
            text = str(payload.get("text", ""))
            candidates.append(
                DenseCandidate(
                    chunk_id=str(payload.get("chunk_id", "")),
                    document_id=str(payload.get("document_id", "")),
                    filename=str(payload.get("filename", "")),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    text=text,
                    token_count=int(payload.get("token_count", max(1, len(text.split())))),
                    start_page=int(payload.get("start_page", source_pages[0])),
                    end_page=int(payload.get("end_page", source_pages[-1])),
                    source_pages=[int(p) for p in source_pages],
                    section=payload.get("section"),
                    dense_rank=len(candidates) + 1,
                    dense_score=round(float(getattr(point, "score", 0.0)), 6),
                )
            )
            if len(candidates) >= top_k:
                break

        return candidates

    @staticmethod
    def _build_qdrant_filter(filters: RetrievalFilters | None) -> Filter | None:
        if filters is None:
            return None

        conditions: list[FieldCondition] = []
        if filters.document_id and filters.document_id.strip():
            conditions.append(
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=filters.document_id.strip()),
                )
            )
        if filters.start_page is not None:
            conditions.append(
                FieldCondition(
                    key="end_page",
                    range=Range(gte=int(filters.start_page)),
                )
            )
        if filters.end_page is not None:
            conditions.append(
                FieldCondition(
                    key="start_page",
                    range=Range(lte=int(filters.end_page)),
                )
            )

        return Filter(must=conditions) if conditions else None

    @staticmethod
    def _matches_post_filters(
        payload: dict[str, Any], filters: RetrievalFilters | None
    ) -> bool:
        if filters is None:
            return True

        if filters.filename and filters.filename.strip():
            if str(payload.get("filename", "")).strip().lower() != filters.filename.strip().lower():
                return False

        if filters.section and filters.section.strip():
            sec = str(payload.get("section") or "").strip().lower()
            if sec != filters.section.strip().lower():
                return False

        return True

    def _query_qdrant(
        self,
        client: Any,
        query_vector: list[float],
        query_filter: Filter | None,
        limit: int,
    ) -> list[Any]:
        try:
            query_points_fn = getattr(client, "query_points", None)
            if callable(query_points_fn):
                response = query_points_fn(
                    collection_name=self.collection_manager.collection_name,
                    query=query_vector,
                    query_filter=query_filter,
                    limit=limit,
                    with_payload=True,
                    with_vectors=False,
                )
                return list(getattr(response, "points", []))

            return list(
                client.search(
                    collection_name=self.collection_manager.collection_name,
                    query_vector=query_vector,
                    query_filter=query_filter,
                    limit=limit,
                    with_payload=True,
                    with_vectors=False,
                )
            )
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Dense Qdrant retrieval failed: {exc}"
            ) from exc
