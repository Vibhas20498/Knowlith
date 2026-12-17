"""Qdrant collection creation, validation, payload indexing, and status checks."""

from typing import Any

from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

from app.models.vector_store import VectorStoreStatusResponse
from app.services.vector_store.client import QdrantClientManager
from app.services.vector_store.exceptions import (
    CollectionConfigError,
    VectorStoreConnectionError,
    VectorStoreError,
)


class QdrantCollectionManager:
    """Safely creates, validates, and inspects the Knowlith Qdrant collection."""

    def __init__(
        self,
        client_manager: QdrantClientManager,
        collection_name: str = "knowlith_research",
        vector_dimension: int = 384,
        distance: Distance = Distance.COSINE,
    ) -> None:
        if not collection_name or not collection_name.strip():
            raise CollectionConfigError("QDRANT_COLLECTION_NAME cannot be empty.")
        if vector_dimension <= 0:
            raise CollectionConfigError("vector_dimension must be greater than 0.")

        self.client_manager = client_manager
        self.collection_name = collection_name.strip()
        self.vector_dimension = vector_dimension
        self.distance = distance

    def collection_exists(self) -> bool:
        """Return True if the configured collection exists in Qdrant."""
        client = self.client_manager.get_client()
        try:
            exists_fn = getattr(client, "collection_exists", None)
            if callable(exists_fn):
                return bool(exists_fn(collection_name=self.collection_name))

            collections_resp = client.get_collections()
            collections = getattr(collections_resp, "collections", [])
            return any(getattr(col, "name", None) == self.collection_name for col in collections)
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Failed to check Qdrant collection '{self.collection_name}': {exc}"
            ) from exc

    def ensure_collection(self) -> None:
        """Create the collection if absent, or validate an existing collection's schema."""
        client = self.client_manager.get_client()
        if self.collection_exists():
            self._validate_existing_collection(client)
            return

        try:
            client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_dimension,
                    distance=self.distance,
                ),
            )
            self._ensure_payload_indexes(client)
        except VectorStoreError:
            raise
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Failed to create Qdrant collection '{self.collection_name}': {exc}"
            ) from exc

    def _validate_existing_collection(self, client: Any) -> None:
        """Verify existing collection vector size and distance match Knowlith's model."""
        try:
            info = client.get_collection(collection_name=self.collection_name)
        except Exception as exc:
            raise VectorStoreConnectionError(
                f"Failed to inspect Qdrant collection '{self.collection_name}': {exc}"
            ) from exc

        vectors_cfg = getattr(getattr(getattr(info, "config", None), "params", None), "vectors", None)
        if isinstance(vectors_cfg, dict):
            vectors_cfg = next(iter(vectors_cfg.values()), None)

        if vectors_cfg is None:
            raise CollectionConfigError(
                f"Collection '{self.collection_name}' is missing vector configuration."
            )

        existing_size = getattr(vectors_cfg, "size", None)
        existing_distance = getattr(vectors_cfg, "distance", None)

        if existing_size != self.vector_dimension:
            raise CollectionConfigError(
                f"Collection '{self.collection_name}' has vector size {existing_size}, "
                f"expected {self.vector_dimension}."
            )

        expected_dist_value = (
            self.distance.value if hasattr(self.distance, "value") else str(self.distance)
        )
        existing_dist_value = (
            existing_distance.value
            if hasattr(existing_distance, "value")
            else str(existing_distance)
        )
        if str(existing_dist_value).upper() != str(expected_dist_value).upper():
            raise CollectionConfigError(
                f"Collection '{self.collection_name}' uses distance '{existing_dist_value}', "
                f"expected '{expected_dist_value}'."
            )

    def _ensure_payload_indexes(self, client: Any) -> None:
        """Create payload indexes for document_id, filename, and section on server/cloud."""
        if type(getattr(client, "_client", None)).__name__ == "QdrantLocal":
            return
        create_index_fn = getattr(client, "create_payload_index", None)
        if not callable(create_index_fn):
            return

        for field_name in ("document_id", "filename", "section"):
            try:
                create_index_fn(
                    collection_name=self.collection_name,
                    field_name=field_name,
                    field_schema=PayloadSchemaType.KEYWORD,
                )
            except NotImplementedError:
                # Some local/in-memory backends do not implement explicit payload indexes.
                break
            except Exception:
                # Payload index optimization is non-fatal when collection is otherwise valid.
                continue

    def get_status(self) -> VectorStoreStatusResponse:
        """Return live Qdrant connection status, collection config, and point count."""
        distance_label = (
            self.distance.value if hasattr(self.distance, "value") else str(self.distance)
        ).upper()

        try:
            client = self.client_manager.get_client()
            exists = self.collection_exists()
            total_points = 0

            if exists:
                self._validate_existing_collection(client)
                count_res = client.count(
                    collection_name=self.collection_name,
                    exact=True,
                )
                total_points = int(getattr(count_res, "count", 0))

            return VectorStoreStatusResponse(
                connected=True,
                mode=self.client_manager.mode,
                collection_name=self.collection_name,
                collection_exists=exists,
                vector_dimension=self.vector_dimension,
                distance_metric=distance_label,
                total_points=total_points,
                message=(
                    f"Connected to Qdrant ({self.client_manager.mode} mode). "
                    + (
                        f"Collection '{self.collection_name}' holds {total_points} vector point(s)."
                        if exists
                        else f"Collection '{self.collection_name}' will be created on first index."
                    )
                ),
            )
        except VectorStoreError as exc:
            return VectorStoreStatusResponse(
                connected=False,
                mode=self.client_manager.mode,
                collection_name=self.collection_name,
                collection_exists=False,
                vector_dimension=self.vector_dimension,
                distance_metric=distance_label,
                total_points=0,
                message=exc.message,
            )
