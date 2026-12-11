"""Custom exceptions for PDF validation and extraction."""


class PDFProcessorError(Exception):
    """Base exception for PDF processing errors."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class PDFValidationError(PDFProcessorError):
    """Raised when an uploaded file fails PDF validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message, status_code=status_code)


class PDFTooLargeError(PDFProcessorError):
    """Raised when an uploaded file exceeds the configured size limit."""

    def __init__(self, max_size_mb: int) -> None:
        super().__init__(
            f"File exceeds the maximum allowed size of {max_size_mb} MB.",
            status_code=413,
        )
