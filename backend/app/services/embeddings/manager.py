"""Thread-safe lifecycle manager for local Sentence Transformer embedding models."""

from collections.abc import Callable
import os
import sys
from threading import Lock
from typing import Any

from app.services.embeddings.exceptions import (
    EmbeddingModelLoadError,
    EmbeddingValidationError,
)

SUPPORTED_DEVICES = frozenset({"cpu", "cuda", "mps"})


def _default_model_loader(model_name: str, device: str) -> Any:
    """Import SentenceTransformer lazily and load the requested model on device."""
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    import torch
    from sentence_transformers import SentenceTransformer

    torch.set_num_threads(1)

    # On Windows systems with tight virtual commit space, low_cpu_mem_usage=True
    # avoids double-allocating model weights during initialization.
    if sys.platform == "win32":
        try:
            return SentenceTransformer(
                model_name,
                device=device,
                model_kwargs={"low_cpu_mem_usage": True},
            )
        except TypeError:
            pass

    return SentenceTransformer(model_name, device=device)


def _get_library_version() -> str:
    """Return installed sentence-transformers version string."""
    try:
        import sentence_transformers

        return getattr(sentence_transformers, "__version__", "unknown")
    except Exception:
        return "unknown"


class EmbeddingModelManager:
    """Initializes, validates, and reuses a single local embedding model instance."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-small-en-v1.5",
        device: str = "cpu",
        expected_dimension: int = 384,
        model_loader: Callable[[str, str], Any] | None = None,
    ) -> None:
        normalized_device = (device or "cpu").strip().lower()
        if normalized_device not in SUPPORTED_DEVICES:
            raise EmbeddingValidationError(
                f"Unsupported embedding device '{device}'. Choose from: {sorted(SUPPORTED_DEVICES)}."
            )
        if not model_name or not model_name.strip():
            raise EmbeddingValidationError("Embedding model_name cannot be empty.")
        if expected_dimension <= 0:
            raise EmbeddingValidationError("expected_dimension must be greater than 0.")

        self.model_name = model_name.strip()
        self.device = normalized_device
        self.expected_dimension = expected_dimension
        self._model_loader = model_loader or _default_model_loader

        self._model: Any = None
        self._model_version: str = _get_library_version()
        self._load_lock = Lock()
        self._inference_lock = Lock()

    @property
    def is_loaded(self) -> bool:
        """Return True when the model has already been initialized in memory."""
        return self._model is not None

    @property
    def model_version(self) -> str:
        """Return the Sentence Transformers runtime version metadata."""
        return self._model_version

    def get_model(self) -> Any:
        """Load the model once on first use and reuse the cached instance."""
        if self._model is not None:
            return self._model

        with self._load_lock:
            if self._model is not None:
                return self._model

            try:
                loaded_model = self._model_loader(self.model_name, self.device)
            except EmbeddingModelLoadError:
                raise
            except Exception as exc:
                # Never silently fall back to another model; surface failure explicitly.
                raise EmbeddingModelLoadError(
                    f"Failed to load embedding model '{self.model_name}' on device '{self.device}': {exc}"
                ) from exc

            dim_getter = getattr(loaded_model, "get_embedding_dimension", None) or getattr(
                loaded_model, "get_sentence_embedding_dimension", None
            )
            if callable(dim_getter):
                reported_dim = dim_getter()
                if reported_dim is not None and int(reported_dim) != self.expected_dimension:
                    raise EmbeddingModelLoadError(
                        f"Model '{self.model_name}' reported dimension {reported_dim}, "
                        f"expected {self.expected_dimension}."
                    )

            self._model_version = _get_library_version()
            self._model = loaded_model
            return self._model

    def encode_batch(
        self,
        texts: list[str],
        batch_size: int = 32,
        normalize_embeddings: bool = True,
    ) -> Any:
        """Run thread-safe batch encoding using the cached model instance."""
        model = self.get_model()

        # Serialize CPU inference so concurrent requests do not oversubscribe RAM/cores.
        with self._inference_lock:
            return model.encode(
                texts,
                batch_size=batch_size,
                normalize_embeddings=normalize_embeddings,
                show_progress_bar=False,
            )

    def unload(self) -> None:
        """Release the cached model reference during application shutdown."""
        with self._load_lock:
            self._model = None
