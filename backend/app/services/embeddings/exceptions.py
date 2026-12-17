"""Custom exceptions for embedding model lifecycle and inference."""


class EmbeddingError(Exception):
    """Base exception for embedding service errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class EmbeddingValidationError(EmbeddingError):
    """Raised when embedding inputs or model outputs fail validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message, status_code=status_code)


class EmbeddingModelLoadError(EmbeddingError):
    """Raised when the configured embedding model cannot be loaded."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code)
