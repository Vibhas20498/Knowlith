"""Document upload, extraction, chunking, embedding, indexing, and deletion endpoints."""

from fastapi import APIRouter, Body, Depends, File, HTTPException, UploadFile

from app.api.v1.dependencies import (
    get_chunking_service,
    get_document_store,
    get_dual_index_synchronizer,
    get_embedding_model_manager,
    get_embedding_service,
    get_pdf_processor,
    shutdown_embedding_model_manager,
)
from app.models.chunk import ChunkDocumentRequest, DocumentChunkingResponse
from app.models.document import DocumentExtractionResponse
from app.models.embedding import DocumentEmbeddingResponse
from app.models.vector_store import (
    DeleteDocumentVectorsResponse,
    IndexDocumentResponse,
)
from app.services.chunking import ChunkingError, TextChunkingService
from app.services.document_store import TemporaryDocumentStore
from app.services.embeddings import EmbeddingError, EmbeddingService
from app.services.pdf_processor import PDFProcessorError, PDFProcessorService
from app.services.retrieval import DualIndexSynchronizer, RetrievalError
from app.services.vector_store import VectorStoreError

# Re-export dependency providers for backwards compatibility with existing imports/tests.
__all__ = [
    "get_chunking_service",
    "get_document_store",
    "get_embedding_model_manager",
    "get_embedding_service",
    "get_pdf_processor",
    "router",
    "shutdown_embedding_model_manager",
]

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post(
    "/upload",
    response_model=DocumentExtractionResponse,
    summary="Upload a PDF and extract page-by-page text",
)
async def upload_document(
    file: UploadFile = File(..., description="Academic PDF document to process"),
    processor: PDFProcessorService = Depends(get_pdf_processor),
    store: TemporaryDocumentStore = Depends(get_document_store),
) -> DocumentExtractionResponse:
    """Validate an uploaded PDF, extract metadata and page text, and cache temporarily."""
    try:
        extraction = await processor.process_upload(file)
    except PDFProcessorError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    store.put(extraction)
    return extraction


@router.post(
    "/{document_id}/chunk",
    response_model=DocumentChunkingResponse,
    summary="Split an extracted document into metadata-preserving text chunks",
)
async def chunk_document(
    document_id: str,
    request: ChunkDocumentRequest | None = Body(default=None),
    store: TemporaryDocumentStore = Depends(get_document_store),
    chunker: TextChunkingService = Depends(get_chunking_service),
) -> DocumentChunkingResponse:
    """Chunk an already uploaded/extracted temporary document by document_id."""
    extracted = store.get(document_id)
    if extracted is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Document '{document_id}' was not found or its temporary session expired. "
                "Please re-upload the PDF."
            ),
        )

    try:
        chunking_result = chunker.chunk_document(
            extracted,
            chunk_size=request.chunk_size if request else None,
            chunk_overlap=request.chunk_overlap if request else None,
        )
    except ChunkingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    store.save_chunks(document_id, chunking_result)
    return chunking_result


@router.post(
    "/{document_id}/embed",
    response_model=DocumentEmbeddingResponse,
    summary="Generate normalized 384-d embeddings for a chunked document",
)
async def embed_document(
    document_id: str,
    store: TemporaryDocumentStore = Depends(get_document_store),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> DocumentEmbeddingResponse:
    """Generate embeddings for an already chunked temporary document."""
    extracted = store.get(document_id)
    if extracted is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Document '{document_id}' was not found or its temporary session expired. "
                "Please re-upload the PDF."
            ),
        )

    chunking_result = store.get_chunks(document_id)
    if chunking_result is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Document '{document_id}' has not been chunked yet. "
                "Please generate text chunks before generating embeddings."
            ),
        )

    try:
        embedded_records, response = await embedding_service.embed_document_chunks(
            chunking_result
        )
    except EmbeddingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    store.save_embeddings(document_id, embedded_records)
    return response


@router.post(
    "/{document_id}/index",
    response_model=IndexDocumentResponse,
    summary="Index a document's generated embeddings into Qdrant and SQLite FTS5",
)
async def index_document(
    document_id: str,
    store: TemporaryDocumentStore = Depends(get_document_store),
    synchronizer: DualIndexSynchronizer = Depends(get_dual_index_synchronizer),
) -> IndexDocumentResponse:
    """Persist embedded chunks into Qdrant and synchronize the BM25 lexical index."""
    extracted = store.get(document_id)
    if extracted is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"Document '{document_id}' was not found or its temporary session expired. "
                "Please re-upload the PDF."
            ),
        )

    embedded_chunks = store.get_embeddings(document_id)
    if embedded_chunks is None:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Document '{document_id}' does not have generated embeddings yet. "
                "Please generate embeddings before indexing in Qdrant."
            ),
        )

    try:
        return await synchronizer.index_document(document_id, embedded_chunks)
    except (VectorStoreError, RetrievalError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.delete(
    "/{document_id}/vectors",
    response_model=DeleteDocumentVectorsResponse,
    summary="Delete all Qdrant vectors and BM25 lexical chunks belonging to a document",
)
async def delete_document_vectors(
    document_id: str,
    synchronizer: DualIndexSynchronizer = Depends(get_dual_index_synchronizer),
) -> DeleteDocumentVectorsResponse:
    """Remove all indexed vectors and lexical chunks associated with document_id."""
    try:
        return await synchronizer.delete_document(document_id)
    except (VectorStoreError, RetrievalError) as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
