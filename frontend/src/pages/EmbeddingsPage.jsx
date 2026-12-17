import EmbeddingsPanel from "../components/EmbeddingsPanel";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { ChunksIcon, EmbeddingsIcon, UploadCloudIcon } from "../components/ui/Icons";

export default function EmbeddingsPage({
  activeEntry,
  isChunking,
  isEmbedding,
  embeddingError,
  isIndexing,
  indexingError,
  isDeletingVectors,
  vectorStoreStatus,
  onGenerateChunks,
  onGenerateEmbeddings,
  onIndexVectors,
  onRequestDeleteVectors,
  onNavigate,
  onOpenQuickUpload,
}) {
  if (!activeEntry) {
    return (
      <EmptyState
        icon={<EmbeddingsIcon className="h-6 w-6" />}
        title="No document selected for embedding generation"
        description="Upload a PDF and generate text chunks before converting those chunks into 384-dimensional vectors."
        action={
          <Button variant="primary" size="md" onClick={onOpenQuickUpload}>
            <UploadCloudIcon className="h-4 w-4" />
            Upload PDF
          </Button>
        }
      />
    );
  }

  if (!activeEntry.chunking) {
    return (
      <EmptyState
        icon={<ChunksIcon className="h-6 w-6" />}
        title="Generate chunks before embedding"
        description={`"${activeEntry.document.metadata?.title || activeEntry.document.filename}" has extracted pages, but needs text chunks before computing embeddings.`}
        action={
          <Button
            variant="primary"
            size="md"
            onClick={() => onGenerateChunks(activeEntry.document.document_id)}
            disabled={isChunking}
          >
            <ChunksIcon className="h-4 w-4" />
            {isChunking ? "Generating Text Chunks..." : "Generate Text Chunks First"}
          </Button>
        }
      />
    );
  }

  return (
    <EmbeddingsPanel
      documentData={activeEntry.document}
      chunkingResult={activeEntry.chunking}
      embeddingResult={activeEntry.embeddings}
      isEmbedding={isEmbedding}
      embeddingError={embeddingError}
      indexingResult={activeEntry.indexing}
      isIndexing={isIndexing}
      indexingError={indexingError}
      isDeletingVectors={isDeletingVectors}
      vectorStoreStatus={vectorStoreStatus}
      onGenerateEmbeddings={() =>
        onGenerateEmbeddings(activeEntry.document.document_id)
      }
      onIndexVectors={() => onIndexVectors(activeEntry.document.document_id)}
      onRequestDeleteVectors={() =>
        onRequestDeleteVectors(
          activeEntry.document.document_id,
          activeEntry.document.metadata?.title || activeEntry.document.filename
        )
      }
      onOpenSemanticSearch={() => onNavigate("search")}
    />
  );
}
