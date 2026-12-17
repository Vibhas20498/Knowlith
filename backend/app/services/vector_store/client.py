"""Single-instance Qdrant client lifecycle manager supporting local and cloud modes."""

from collections.abc import Callable
from pathlib import Path
from threading import Lock
from typing import Any

from app.services.vector_store.exceptions import (
    VectorStoreConfigError,
    VectorStoreConnectionError,
)

SUPPORTED_MODES = frozenset({"local", "cloud"})


def _default_local_client_factory(local_path: Path) -> Any:
    """Create a persistent local QdrantClient instance."""
    from qdrant_client import QdrantClient

    return QdrantClient(path=str(local_path))


def _default_cloud_client_factory(url: str, api_key: str) -> Any:
    """Create a Qdrant Cloud client instance."""
    from qdrant_client import QdrantClient

    return QdrantClient(url=url, api_key=api_key)


class QdrantClientManager:
    """Manages one reusable QdrantClient instance for local persistence or Qdrant Cloud."""

    def __init__(
        self,
        mode: str = "local",
        local_path: Path | str = "./data/qdrant",
        url: str = "",
        api_key: str = "",
        local_client_factory: Callable[[Path], Any] | None = None,
        cloud_client_factory: Callable[[str, str], Any] | None = None,
    ) -> None:
        normalized_mode = (mode or "local").strip().lower()
        if normalized_mode not in SUPPORTED_MODES:
            raise VectorStoreConfigError(
                f"Unsupported QDRANT_MODE '{mode}'. Choose 'local' or 'cloud'."
            )

        self.mode = normalized_mode
        self.local_path = Path(local_path)
        self.url = (url or "").strip()
        self.api_key = (api_key or "").strip()

        if self.mode == "cloud":
            if not self.url:
                raise VectorStoreConfigError(
                    "QDRANT_URL must be configured when QDRANT_MODE is 'cloud'. "
                    "Will not fall back to local mode."
                )
            if not self.api_key:
                raise VectorStoreConfigError(
                    "QDRANT_API_KEY must be configured when QDRANT_MODE is 'cloud'. "
                    "Will not fall back to local mode."
                )
        elif not str(self.local_path).strip():
            raise VectorStoreConfigError(
                "QDRANT_LOCAL_PATH must be configured when QDRANT_MODE is 'local'."
            )

        self._local_client_factory = local_client_factory or _default_local_client_factory
        self._cloud_client_factory = cloud_client_factory or _default_cloud_client_factory
        self._client: Any = None
        self._lock = Lock()

    def get_client(self) -> Any:
        """Return the active QdrantClient instance, initializing it once on first use."""
        if self._client is not None:
            return self._client

        with self._lock:
            if self._client is not None:
                return self._client

            try:
                if self.mode == "cloud":
                    self._client = self._cloud_client_factory(self.url, self.api_key)
                else:
                    self.local_path.mkdir(parents=True, exist_ok=True)
                    self._client = self._local_client_factory(self.local_path)
                return self._client
            except VectorStoreConfigError:
                raise
            except Exception as exc:
                raise VectorStoreConnectionError(
                    f"Failed to initialize Qdrant client in '{self.mode}' mode: {exc}"
                ) from exc

    def close(self) -> None:
        """Close the active QdrantClient cleanly on application shutdown."""
        with self._lock:
            if self._client is not None:
                close_fn = getattr(self._client, "close", None)
                if callable(close_fn):
                    try:
                        close_fn()
                    except Exception:
                        pass
                self._client = None
