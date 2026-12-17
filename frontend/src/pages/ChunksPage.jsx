import ChunksViewer from "../components/ChunksViewer";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { ChunksIcon, UploadCloudIcon } from "../components/ui/Icons";

export default function ChunksPage({
  activeEntry,
  isChunking,
  chunkError,
  isEmbedding,
  onGenerateChunks,
  onGenerateEmbeddings,
  onNavigate,
  onOpenQuickUpload,
}) {
  if (!activeEntry) {
    return (
      <EmptyState
        icon={<ChunksIcon className="h-6 w-6" />}
        title="No document selected for chunk exploration"
        description="Upload a research paper PDF first, then split its extracted pages into metadata-preserving text chunks."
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
      <div className="space-y-4">
        {chunkError && (
          <div
            role="alert"
            className="rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-sm font-medium text-[#B82D14]"
          >
            {chunkError}
          </div>
        )}

        <EmptyState
          icon={<ChunksIcon className="h-6 w-6" />}
          title={`Ready to chunk "${activeEntry.document.metadata?.title || activeEntry.document.filename}"`}
          description="Generate overlapping ~800-token chunks while preserving exact source page numbers and detected academic section headings."
          action={
            <div className="flex flex-wrap justify-center gap-2.5">
              <Button
                variant="primary"
                size="md"
                onClick={() => onGenerateChunks(activeEntry.document.document_id)}
                disabled={isChunking}
              >
                <ChunksIcon className="h-4 w-4" />
                {isChunking ? "Generating Text Chunks..." : "Generate Text Chunks"}
              </Button>
              <Button
                variant="secondary"
                size="md"
                onClick={() => onNavigate("preview")}
              >
                View Extracted Pages
              </Button>
            </div>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {chunkError && (
        <div
          role="alert"
          className="rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-sm font-medium text-[#B82D14]"
        >
          {chunkError}
        </div>
      )}

      <ChunksViewer
        chunkingResult={activeEntry.chunking}
        embeddingResult={activeEntry.embeddings}
        isEmbedding={isEmbedding}
        onGenerateEmbeddings={async () => {
          const ok = await onGenerateEmbeddings(activeEntry.document.document_id);
          if (ok) {
            onNavigate("embeddings");
          }
        }}
        onOpenEmbeddingsView={() => onNavigate("embeddings")}
      />
    </div>
  );
}
