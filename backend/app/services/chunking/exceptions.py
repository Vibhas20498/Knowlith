"""Custom exceptions for text chunking."""


class ChunkingError(Exception):
    """Base exception for text chunking errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
