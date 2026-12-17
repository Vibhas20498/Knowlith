"""Custom exceptions for hybrid retrieval, BM25, reranking, and index sync."""


class RetrievalError(Exception):
    """Base exception for retrieval pipeline failures."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class RetrievalValidationError(RetrievalError):
    """Raised when retrieval queries or filter arguments are invalid."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message, status_code=status_code)


class LexicalStoreError(RetrievalError):
    """Raised when SQLite FTS5 lexical store operations fail."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code)


class RerankerError(RetrievalError):
    """Raised when cross-encoder reranking is requested but fails."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code)


class IndexSyncError(RetrievalError):
    """Raised when Qdrant and SQLite FTS5 indexes disagree after partial failure."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message, status_code=status_code)
