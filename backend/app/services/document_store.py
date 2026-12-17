"""Bounded, TTL-expiring in-memory store for temporary extracted documents, chunks, and embeddings."""

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
import time

from app.models.chunk import DocumentChunkingResponse
from app.models.document import DocumentExtractionResponse
from app.models.embedding import EmbeddedChunk


@dataclass
class _StoredEntry:
    document: DocumentExtractionResponse
    expires_at: float
    chunking: DocumentChunkingResponse | None = None
    embeddings: list[EmbeddedChunk] | None = None


class TemporaryDocumentStore:
    """Thread-safe temporary cache bridging extraction, chunking, and embedding requests.

    Avoids permanent persistence while keeping memory bounded via TTL expiration
    and LRU eviction.
    """

    def __init__(self, ttl_seconds: int = 3600, max_items: int = 50) -> None:
        self.ttl_seconds = max(1, ttl_seconds)
        self.max_items = max(1, max_items)
        self._entries: OrderedDict[str, _StoredEntry] = OrderedDict()
        self._lock = Lock()

    def _purge_expired_locked(self, now: float) -> None:
        expired_keys = [
            key for key, entry in self._entries.items() if entry.expires_at <= now
        ]
        for key in expired_keys:
            del self._entries[key]

    def put(self, document: DocumentExtractionResponse) -> None:
        """Store or refresh a temporarily extracted document."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            if document.document_id in self._entries:
                self._entries.move_to_end(document.document_id)
            self._entries[document.document_id] = _StoredEntry(
                document=document,
                expires_at=now + self.ttl_seconds,
            )
            while len(self._entries) > self.max_items:
                self._entries.popitem(last=False)

    def get(self, document_id: str) -> DocumentExtractionResponse | None:
        """Retrieve a non-expired extracted document by ID, or None if unavailable."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._entries.get(document_id)
            if entry is None:
                return None
            self._entries.move_to_end(document_id)
            return entry.document

    def save_chunks(
        self, document_id: str, chunking: DocumentChunkingResponse
    ) -> bool:
        """Attach chunking output to a cached document and clear stale embeddings."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._entries.get(document_id)
            if entry is None:
                return False
            entry.chunking = chunking
            entry.embeddings = None
            entry.expires_at = now + self.ttl_seconds
            self._entries.move_to_end(document_id)
            return True

    def get_chunks(self, document_id: str) -> DocumentChunkingResponse | None:
        """Retrieve cached chunking output for a document, or None if not yet chunked."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._entries.get(document_id)
            if entry is None:
                return None
            self._entries.move_to_end(document_id)
            return entry.chunking

    def save_embeddings(
        self, document_id: str, embeddings: list[EmbeddedChunk]
    ) -> bool:
        """Store generated embedded chunks temporarily alongside the document."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._entries.get(document_id)
            if entry is None:
                return False
            entry.embeddings = embeddings
            entry.expires_at = now + self.ttl_seconds
            self._entries.move_to_end(document_id)
            return True

    def get_embeddings(self, document_id: str) -> list[EmbeddedChunk] | None:
        """Retrieve cached embedded chunks for a document."""
        now = time.monotonic()
        with self._lock:
            self._purge_expired_locked(now)
            entry = self._entries.get(document_id)
            if entry is None:
                return None
            self._entries.move_to_end(document_id)
            return entry.embeddings

    def clear(self) -> None:
        """Remove all temporarily stored documents, chunks, and embeddings."""
        with self._lock:
            self._entries.clear()
