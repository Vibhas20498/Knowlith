"""Optional lazy-loaded cross-encoder reranking stage for top hybrid candidates."""

from collections.abc import Callable
import os
import sys
from threading import Lock
from typing import Any

from app.services.retrieval.exceptions import RerankerError, RetrievalValidationError
from app.services.retrieval.fusion import FusedCandidate

SUPPORTED_DEVICES = frozenset({"cpu", "cuda", "mps"})


def _default_cross_encoder_loader(model_name: str, device: str) -> Any:
    """Import CrossEncoder lazily and load on CPU with compact memory settings."""
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    import torch
    from sentence_transformers import CrossEncoder

    torch.set_num_threads(1)

    if sys.platform == "win32":
        try:
            return CrossEncoder(
                model_name,
                device=device,
                model_kwargs={"low_cpu_mem_usage": True},
            )
        except TypeError:
            pass

    return CrossEncoder(model_name, device=device)


class CrossEncoderReranker:
    """Thread-safe lazy singleton manager for optional cross-encoder reranking."""

    def __init__(
        self,
        model_name: str = "cross-encoder/ms-marco-MiniLM-L-6-v2",
        device: str = "cpu",
        default_top_k: int = 10,
        model_loader: Callable[[str, str], Any] | None = None,
    ) -> None:
        normalized_device = (device or "cpu").strip().lower()
        if normalized_device not in SUPPORTED_DEVICES:
            raise RetrievalValidationError(
                f"Unsupported reranker device '{device}'."
            )
        if not model_name or not model_name.strip():
            raise RetrievalValidationError("Reranker model_name cannot be empty.")
        if default_top_k <= 0:
            raise RetrievalValidationError("reranker default_top_k must be > 0.")

        self.model_name = model_name.strip()
        self.device = normalized_device
        self.default_top_k = default_top_k
        self._model_loader = model_loader or _default_cross_encoder_loader
        self._model: Any = None
        self._load_lock = Lock()
        self._inference_lock = Lock()

    @property
    def is_loaded(self) -> bool:
        """Return True when the cross-encoder has already been loaded."""
        return self._model is not None

    def get_model(self) -> Any:
        """Load the cross-encoder once on first explicit reranking request."""
        if self._model is not None:
            return self._model

        with self._load_lock:
            if self._model is not None:
                return self._model

            try:
                self._model = self._model_loader(self.model_name, self.device)
                return self._model
            except RerankerError:
                raise
            except Exception as exc:
                raise RerankerError(
                    f"Failed to load cross-encoder reranker '{self.model_name}': {exc}. "
                    "Disable reranking (enable_reranking=false) to continue with RRF hybrid retrieval."
                ) from exc

    def rerank(
        self,
        query: str,
        candidates: list[FusedCandidate],
        rerank_top_k: int | None = None,
    ) -> list[FusedCandidate]:
        """Rerank the top-K hybrid candidates without modifying unreranked tail items."""
        if not candidates:
            return []

        limit = self.default_top_k if rerank_top_k is None else min(rerank_top_k, len(candidates))
        if limit <= 0:
            return list(candidates)

        head = candidates[:limit]
        tail = candidates[limit:]

        model = self.get_model()
        pairs = [(query, cand.text) for cand in head]

        try:
            with self._inference_lock:
                raw_scores = model.predict(pairs, show_progress_bar=False)
        except Exception as exc:
            raise RerankerError(
                f"Cross-encoder reranking inference failed: {exc}. "
                "Disable reranking to continue with RRF hybrid retrieval."
            ) from exc

        if hasattr(raw_scores, "tolist"):
            raw_scores = raw_scores.tolist()

        if len(raw_scores) != len(head):
            raise RerankerError(
                f"Reranker returned {len(raw_scores)} scores for {len(head)} candidates."
            )

        reranked_head: list[FusedCandidate] = []
        for cand, score in zip(head, raw_scores, strict=True):
            cand.reranker_score = round(float(score), 6)
            if "reranker" not in cand.retrieval_sources:
                cand.retrieval_sources.append("reranker")
            reranked_head.append(cand)

        reranked_head.sort(
            key=lambda c: (
                -(c.reranker_score if c.reranker_score is not None else float("-inf")),
                -c.rrf_score,
            )
        )
        return reranked_head + tail

    def unload(self) -> None:
        """Release cached cross-encoder weights during shutdown."""
        with self._load_lock:
            self._model = None
