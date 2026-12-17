"""Shared FastAPI dependency providers and singleton lifecycle helpers."""

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.chunking import TextChunkingService
from app.services.document_store import TemporaryDocumentStore
from app.services.embeddings import EmbeddingModelManager, EmbeddingService
from app.services.pdf_processor import PDFProcessorService
from app.services.retrieval import (
    BM25LexicalStore,
    ContextAssembler,
    CrossEncoderReranker,
    DenseRetriever,
    DualIndexSynchronizer,
    HybridRetriever,
)
from app.services.vector_store import (
    DocumentVectorDeleter,
    QdrantClientManager,
    QdrantCollectionManager,
    SemanticSearchService,
    VectorIndexer,
)

_document_store: TemporaryDocumentStore | None = None
_embedding_model_manager: EmbeddingModelManager | None = None
_qdrant_client_manager: QdrantClientManager | None = None
_bm25_lexical_store: BM25LexicalStore | None = None
_cross_encoder_reranker: CrossEncoderReranker | None = None


def get_pdf_processor(
    settings: Settings = Depends(get_settings),
) -> PDFProcessorService:
    """Provide a configured PDF processor service instance."""
    return PDFProcessorService(max_upload_size_mb=settings.max_upload_size_mb)


def get_document_store(
    settings: Settings = Depends(get_settings),
) -> TemporaryDocumentStore:
    """Provide the shared temporary in-memory document store."""
    global _document_store
    if _document_store is None:
        _document_store = TemporaryDocumentStore(
            ttl_seconds=settings.temp_document_ttl_seconds,
            max_items=settings.temp_document_max_items,
        )
    return _document_store


def get_chunking_service(
    settings: Settings = Depends(get_settings),
) -> TextChunkingService:
    """Provide a configured text chunking service instance."""
    return TextChunkingService(
        default_chunk_size=settings.default_chunk_size_tokens,
        default_chunk_overlap=settings.default_chunk_overlap_tokens,
    )


def get_embedding_model_manager(
    settings: Settings = Depends(get_settings),
) -> EmbeddingModelManager:
    """Provide the shared singleton EmbeddingModelManager reused across requests."""
    global _embedding_model_manager
    if _embedding_model_manager is None:
        _embedding_model_manager = EmbeddingModelManager(
            model_name=settings.embedding_model_name,
            device=settings.embedding_device,
            expected_dimension=settings.embedding_dimension,
        )
    return _embedding_model_manager


def get_embedding_service(
    settings: Settings = Depends(get_settings),
    model_manager: EmbeddingModelManager = Depends(get_embedding_model_manager),
) -> EmbeddingService:
    """Provide an EmbeddingService backed by the shared model manager."""
    return EmbeddingService(
        model_manager=model_manager,
        batch_size=settings.embedding_batch_size,
        expected_dimension=settings.embedding_dimension,
        normalize_embeddings=True,
    )


def get_qdrant_client_manager(
    settings: Settings = Depends(get_settings),
) -> QdrantClientManager:
    """Provide the shared singleton QdrantClientManager reused across requests."""
    global _qdrant_client_manager
    if _qdrant_client_manager is None:
        _qdrant_client_manager = QdrantClientManager(
            mode=settings.qdrant_mode,
            local_path=settings.resolved_qdrant_local_path,
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
        )
    return _qdrant_client_manager


def get_qdrant_collection_manager(
    settings: Settings = Depends(get_settings),
    client_manager: QdrantClientManager = Depends(get_qdrant_client_manager),
) -> QdrantCollectionManager:
    """Provide a QdrantCollectionManager configured for Knowlith's embedding dimension."""
    return QdrantCollectionManager(
        client_manager=client_manager,
        collection_name=settings.qdrant_collection_name,
        vector_dimension=settings.embedding_dimension,
    )


def get_vector_indexer(
    settings: Settings = Depends(get_settings),
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
) -> VectorIndexer:
    """Provide a VectorIndexer bound to the active collection and embedding settings."""
    return VectorIndexer(
        collection_manager=collection_manager,
        expected_model_name=settings.embedding_model_name,
        expected_dimension=settings.embedding_dimension,
        batch_size=settings.qdrant_upsert_batch_size,
    )


def get_document_vector_deleter(
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
) -> DocumentVectorDeleter:
    """Provide a DocumentVectorDeleter bound to the active collection."""
    return DocumentVectorDeleter(collection_manager=collection_manager)


def get_semantic_search_service(
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> SemanticSearchService:
    """Provide a SemanticSearchService reusing the shared embedding model and Qdrant client."""
    return SemanticSearchService(
        collection_manager=collection_manager,
        embedding_service=embedding_service,
    )


def get_bm25_lexical_store(
    settings: Settings = Depends(get_settings),
) -> BM25LexicalStore:
    """Provide the shared singleton SQLite FTS5 lexical store."""
    global _bm25_lexical_store
    if _bm25_lexical_store is None:
        _bm25_lexical_store = BM25LexicalStore(
            db_path=settings.resolved_sqlite_fts_path
        )
    return _bm25_lexical_store


def get_cross_encoder_reranker(
    settings: Settings = Depends(get_settings),
) -> CrossEncoderReranker:
    """Provide the shared lazy-loading CrossEncoderReranker singleton."""
    global _cross_encoder_reranker
    if _cross_encoder_reranker is None:
        _cross_encoder_reranker = CrossEncoderReranker(
            model_name=settings.reranker_model_name,
            device=settings.reranker_device,
            default_top_k=settings.reranker_top_k,
        )
    return _cross_encoder_reranker


def get_dual_index_synchronizer(
    vector_indexer: VectorIndexer = Depends(get_vector_indexer),
    vector_deleter: DocumentVectorDeleter = Depends(get_document_vector_deleter),
    lexical_store: BM25LexicalStore = Depends(get_bm25_lexical_store),
) -> DualIndexSynchronizer:
    """Provide a DualIndexSynchronizer keeping Qdrant and SQLite FTS5 consistent."""
    return DualIndexSynchronizer(
        vector_indexer=vector_indexer,
        vector_deleter=vector_deleter,
        lexical_store=lexical_store,
    )


def get_dense_retriever(
    collection_manager: QdrantCollectionManager = Depends(get_qdrant_collection_manager),
    embedding_service: EmbeddingService = Depends(get_embedding_service),
) -> DenseRetriever:
    """Provide a DenseRetriever bound to Qdrant and BAAI/bge-small-en-v1.5."""
    return DenseRetriever(
        collection_manager=collection_manager,
        embedding_service=embedding_service,
    )


def get_hybrid_retriever(
    settings: Settings = Depends(get_settings),
    dense_retriever: DenseRetriever = Depends(get_dense_retriever),
    lexical_store: BM25LexicalStore = Depends(get_bm25_lexical_store),
    reranker: CrossEncoderReranker = Depends(get_cross_encoder_reranker),
) -> HybridRetriever:
    """Provide the complete Phase 6 HybridRetriever pipeline."""
    return HybridRetriever(
        dense_retriever=dense_retriever,
        lexical_store=lexical_store,
        reranker=reranker,
        context_assembler=ContextAssembler(),
        rrf_k=settings.rrf_k,
        default_reranker_top_k=settings.reranker_top_k,
    )


def shutdown_embedding_model_manager() -> None:
    """Unload any cached embedding model cleanly during application shutdown."""
    global _embedding_model_manager
    if _embedding_model_manager is not None:
        _embedding_model_manager.unload()
        _embedding_model_manager = None


def shutdown_qdrant_client_manager() -> None:
    """Close the active Qdrant client cleanly during application shutdown."""
    global _qdrant_client_manager
    if _qdrant_client_manager is not None:
        _qdrant_client_manager.close()
        _qdrant_client_manager = None


def shutdown_bm25_lexical_store() -> None:
    """Close the SQLite FTS5 connection cleanly during application shutdown."""
    global _bm25_lexical_store
    if _bm25_lexical_store is not None:
        _bm25_lexical_store.close()
        _bm25_lexical_store = None


def shutdown_cross_encoder_reranker() -> None:
    """Release any loaded cross-encoder weights during application shutdown."""
    global _cross_encoder_reranker
    if _cross_encoder_reranker is not None:
        _cross_encoder_reranker.unload()
        _cross_encoder_reranker = None
