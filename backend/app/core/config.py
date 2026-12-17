"""Core configuration and application settings."""

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.is_file():
    load_dotenv(dotenv_path=ENV_FILE)


def _parse_cors_origins(raw_origins: str) -> list[str]:
    """Parse a comma-separated CORS origins string into a clean list."""
    return [origin.strip() for origin in raw_origins.split(",") if origin.strip()]


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    app_name: str = os.getenv("APP_NAME", "Knowlith")
    app_tagline: str = "Understand Research. Connect Ideas. Discover Knowledge."
    app_env: str = os.getenv("APP_ENV", "development")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    api_v1_prefix: str = os.getenv("API_V1_PREFIX", "/api/v1")
    max_upload_size_mb: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "20"))
    default_chunk_size_tokens: int = int(os.getenv("CHUNK_SIZE_TOKENS", "800"))
    default_chunk_overlap_tokens: int = int(os.getenv("CHUNK_OVERLAP_TOKENS", "120"))
    temp_document_ttl_seconds: int = int(os.getenv("TEMP_DOCUMENT_TTL_SECONDS", "3600"))
    temp_document_max_items: int = int(os.getenv("TEMP_DOCUMENT_MAX_ITEMS", "50"))
    embedding_model_name: str = os.getenv(
        "EMBEDDING_MODEL_NAME", "BAAI/bge-small-en-v1.5"
    )
    embedding_device: str = os.getenv("EMBEDDING_DEVICE", "cpu")
    embedding_batch_size: int = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))
    embedding_dimension: int = int(os.getenv("EMBEDDING_DIMENSION", "384"))
    qdrant_mode: str = os.getenv("QDRANT_MODE", "local")
    qdrant_local_path: str = os.getenv("QDRANT_LOCAL_PATH", "./data/qdrant")
    qdrant_collection_name: str = os.getenv(
        "QDRANT_COLLECTION_NAME", "knowlith_research"
    )
    qdrant_url: str = os.getenv("QDRANT_URL", "")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    qdrant_upsert_batch_size: int = int(os.getenv("QDRANT_UPSERT_BATCH_SIZE", "64"))
    sqlite_fts_path: str = os.getenv("SQLITE_FTS_PATH", "./data/knowlith_lexical.db")
    rrf_k: int = int(os.getenv("RRF_K", "60"))
    default_retrieval_candidate_k: int = int(os.getenv("RETRIEVAL_CANDIDATE_K", "20"))
    default_max_context_tokens: int = int(os.getenv("MAX_CONTEXT_TOKENS", "3000"))
    reranker_enabled: bool = (
        os.getenv("RERANKER_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
    )
    reranker_model_name: str = os.getenv(
        "RERANKER_MODEL_NAME", "cross-encoder/ms-marco-MiniLM-L-6-v2"
    )
    reranker_top_k: int = int(os.getenv("RERANKER_TOP_K", "10"))
    reranker_device: str = os.getenv("RERANKER_DEVICE", "cpu")
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_cors_origins(
            os.getenv(
                "BACKEND_CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173",
            )
        )
    )

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def resolved_qdrant_local_path(self) -> Path:
        """Resolve QDRANT_LOCAL_PATH relative to backend/ when a relative path is given."""
        raw = Path(self.qdrant_local_path)
        if raw.is_absolute():
            return raw
        return (BASE_DIR / raw).resolve()

    @property
    def resolved_sqlite_fts_path(self) -> Path:
        """Resolve SQLITE_FTS_PATH relative to backend/ when a relative path is given."""
        raw = Path(self.sqlite_fts_path)
        if raw.is_absolute():
            return raw
        return (BASE_DIR / raw).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
