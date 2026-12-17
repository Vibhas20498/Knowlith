import DocumentPreview from "../components/DocumentPreview";
import Button from "../components/ui/Button";
import EmptyState from "../components/ui/EmptyState";
import { PreviewIcon, UploadCloudIcon } from "../components/ui/Icons";

export default function PreviewPage({
  activeEntry,
  isChunking,
  chunkError,
  onGenerateChunks,
  onNavigate,
  onOpenQuickUpload,
}) {
  if (!activeEntry) {
    return (
      <EmptyState
        icon={<PreviewIcon className="h-6 w-6" />}
        title="No document selected for preview"
        description="Upload a research paper PDF or choose one from your session library to inspect page-by-page extracted text."
        action={
          <div className="flex flex-wrap justify-center gap-2.5">
            <Button variant="primary" size="md" onClick={onOpenQuickUpload}>
              <UploadCloudIcon className="h-4 w-4" />
              Upload PDF
            </Button>
            <Button
              variant="secondary"
              size="md"
              onClick={() => onNavigate("documents")}
            >
              Go to Documents
            </Button>
          </div>
        }
      />
    );
  }

  return (
    <DocumentPreview
      documentData={activeEntry.document}
      chunkingResult={activeEntry.chunking}
      isChunking={isChunking}
      chunkError={chunkError}
      onGenerateChunks={() => onGenerateChunks(activeEntry.document.document_id)}
      onOpenChunksView={() => onNavigate("chunks")}
      onOpenUploadAnother={onOpenQuickUpload}
    />
  );
}
