"""Document upload and text extraction endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.config import Settings, get_settings
from app.models.document import DocumentExtractionResponse
from app.services.pdf_processor import PDFProcessorError, PDFProcessorService

router = APIRouter(prefix="/documents", tags=["documents"])


def get_pdf_processor(
    settings: Settings = Depends(get_settings),
) -> PDFProcessorService:
    """Provide a configured PDF processor service instance."""
    return PDFProcessorService(max_upload_size_mb=settings.max_upload_size_mb)


@router.post(
    "/upload",
    response_model=DocumentExtractionResponse,
    summary="Upload a PDF and extract page-by-page text",
)
async def upload_document(
    file: UploadFile = File(..., description="Academic PDF document to process"),
    processor: PDFProcessorService = Depends(get_pdf_processor),
) -> DocumentExtractionResponse:
    """Validate an uploaded PDF, extract metadata and page text, and return JSON."""
    try:
        return await processor.process_upload(file)
    except PDFProcessorError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
