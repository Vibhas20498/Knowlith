"""Custom exceptions for Qdrant vector database operations."""


class VectorStoreError(Exception):
    """Base exception for vector database errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class VectorStoreConfigError(VectorStoreError):
    """Raised when Qdrant mode or credentials are misconfigured."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message, status_code=status_code)


class VectorStoreConnectionError(VectorStoreError):
    """Raised when Qdrant cannot be reached or initialized."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code)


class CollectionConfigError(VectorStoreError):
    """Raised when an existing Qdrant collection has incompatible settings."""

    def __init__(self, message: str, status_code: int = 409) -> None:
        super().__init__(message, status_code=status_code)


class VectorValidationError(VectorStoreError):
    """Raised when vectors, queries, or metadata fail validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message, status_code=status_code)
