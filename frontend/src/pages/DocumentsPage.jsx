import { useMemo, useState } from "react";
import PdfDropzone from "../components/PdfDropzone";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import EmptyState from "../components/ui/EmptyState";
import {
  ChunksIcon,
  DocumentIcon,
  EmbeddingsIcon,
  PreviewIcon,
} from "../components/ui/Icons";
import Input from "../components/ui/Input";
import { formatFileSize, formatShortTime } from "../utils/formatters";

const FILTERS = [
  { id: "all", label: "All Papers" },
  { id: "completed", label: "Completed" },
  { id: "partial", label: "Partial / Scanned" },
  { id: "chunked", label: "Chunked" },
  { id: "embedded", label: "Embedded" },
  { id: "indexed", label: "Indexed" },
];

export default function DocumentsPage({
  documents,
  activeDocumentId,
  selectedFile,
  onSelectFile,
  onClearFile,
  onUpload,
  isUploading,
  uploadProgress,
  stageLabel,
  uploadError,
  uploadSuccess,
  onSelectDocument,
  onRequestDeleteVectors,
  onNavigate,
}) {
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [viewMode, setViewMode] = useState("grid"); // "grid" | "list"

  const filteredDocuments = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    return [...documents].reverse().filter((entry) => {
      const { document: doc, chunking, embeddings, indexing } = entry;

      if (statusFilter === "completed" && doc.extraction_status !== "completed") {
        return false;
      }
      if (
        statusFilter === "partial" &&
        doc.extraction_status === "completed"
      ) {
        return false;
      }
      if (statusFilter === "chunked" && !chunking) {
        return false;
      }
      if (
        statusFilter === "embedded" &&
        embeddings?.processing_status !== "completed"
      ) {
        return false;
      }
      if (statusFilter === "indexed" && indexing?.status !== "indexed") {
        return false;
      }

      if (!query) return true;
      const haystack = [
        doc.filename,
        doc.metadata?.title,
        doc.metadata?.author,
        doc.metadata?.subject,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return haystack.includes(query);
    });
  }, [documents, searchQuery, statusFilter]);

  const openDocumentAt = (documentId, targetView) => {
    onSelectDocument(documentId);
    onNavigate(targetView);
  };

  return (
    <div className="space-y-8">
      <section aria-label="Upload new research paper" className="space-y-4">
        {uploadError && (
          <div
            role="alert"
            className="rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-sm font-medium text-[#B82D14]"
          >
            {uploadError}
          </div>
        )}

        {uploadSuccess && (
          <div
            role="status"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#94CC14]/50 bg-[#EEF9CE] px-4 py-3 text-sm font-medium text-[#142204]"
          >
            <span>{uploadSuccess}</span>
            {activeDocumentId && (
              <Button
                variant="ink"
                size="sm"
                onClick={() => onNavigate("preview")}
              >
                Open Document Preview →
              </Button>
            )}
          </div>
        )}

        <PdfDropzone
          selectedFile={selectedFile}
          onSelectFile={onSelectFile}
          onClearFile={onClearFile}
          onUpload={onUpload}
          isUploading={isUploading}
          uploadProgress={uploadProgress}
          stageLabel={stageLabel}
        />
      </section>

      <section aria-label="Session document library" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-semibold text-[#111118]">
              Session Document Library
            </h2>
            <p className="text-xs text-[#454354]">
              {documents.length} uploaded paper{documents.length === 1 ? "" : "s"} in
              temporary session memory
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onClear={() => setSearchQuery("")}
              placeholder="Search title, filename, author..."
              className="w-full sm:w-72"
            />
            <div className="inline-flex rounded-xl border border-[#E5DFD3] bg-white p-1">
              <button
                type="button"
                onClick={() => setViewMode("grid")}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                  viewMode === "grid"
                    ? "bg-[#111118] text-[#FAF8F4]"
                    : "text-[#454354] hover:text-[#111118]"
                }`}
              >
                Grid
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                className={`rounded-lg px-2.5 py-1 text-xs font-medium transition ${
                  viewMode === "list"
                    ? "bg-[#111118] text-[#FAF8F4]"
                    : "text-[#454354] hover:text-[#111118]"
                }`}
              >
                List
              </button>
            </div>
          </div>
        </div>

        {documents.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {FILTERS.map((filter) => {
              const active = statusFilter === filter.id;
              return (
                <button
                  key={filter.id}
                  type="button"
                  onClick={() => setStatusFilter(filter.id)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                    active
                      ? "border-[#632BFF] bg-[#EFE9FF] text-[#4C1FD4]"
                      : "border-[#E5DFD3] bg-white text-[#454354] hover:border-[#D2C9B8]"
                  }`}
                >
                  {filter.label}
                </button>
              );
            })}
          </div>
        )}

        {documents.length === 0 ? (
          <EmptyState
            icon={<DocumentIcon className="h-6 w-6" />}
            title="Your document library is empty"
            description="Drop an academic PDF above to extract its text page by page and unlock chunking and embedding workflows."
          />
        ) : filteredDocuments.length === 0 ? (
          <EmptyState
            icon={<DocumentIcon className="h-6 w-6" />}
            title="No matching documents"
            description="Adjust your search query or status filter to inspect uploaded papers."
            action={
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  setSearchQuery("");
                  setStatusFilter("all");
                }}
              >
                Reset Filters
              </Button>
            }
          />
        ) : (
          <div
            className={
              viewMode === "grid"
                ? "grid gap-4 md:grid-cols-2"
                : "space-y-3"
            }
          >
            {filteredDocuments.map((entry) => {
              const { document: doc, chunking, embeddings, indexing, uploadedAt } = entry;
              const isSelected = activeDocumentId === doc.document_id;

              return (
                <Card
                  key={doc.document_id}
                  interactive
                  className={`p-5 ${
                    isSelected ? "border-[#632BFF] ring-2 ring-[#632BFF]/12" : ""
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex min-w-0 items-start gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#111118] font-mono text-xs font-semibold text-[#FAF8F4]">
                        PDF
                      </div>
                      <div className="min-w-0">
                        <h3 className="truncate font-display text-base font-semibold text-[#111118]">
                          {doc.metadata?.title || doc.filename}
                        </h3>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#757285]">
                          {doc.filename}
                        </p>
                      </div>
                    </div>

                    {isSelected && <Badge tone="violet">Active</Badge>}
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2">
                    <Badge
                      tone={
                        doc.extraction_status === "completed" ? "lime" : "coral"
                      }
                    >
                      {doc.extraction_status === "completed"
                        ? "Extracted"
                        : doc.extraction_status === "partial"
                          ? "Partial OCR"
                          : "No Extractable Text"}
                    </Badge>
                    <Badge tone="neutral" className="font-mono">
                      {doc.total_pages} page{doc.total_pages === 1 ? "" : "s"}
                    </Badge>
                    <Badge tone="neutral" className="font-mono">
                      {formatFileSize(doc.file_size)}
                    </Badge>
                    {chunking && (
                      <Badge tone="sky" className="font-mono">
                        {chunking.total_chunks} chunks
                      </Badge>
                    )}
                    {embeddings?.processing_status === "completed" && (
                      <Badge tone="violet" className="font-mono">
                        384d vectors
                      </Badge>
                    )}
                    {indexing?.status === "indexed" && (
                      <Badge tone="sky" className="font-mono">
                        Indexed in Qdrant
                      </Badge>
                    )}
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[#F3EFE7] pt-3.5">
                    <div className="font-mono text-[11px] text-[#757285]">
                      {doc.metadata?.author
                        ? `${doc.metadata.author} · `
                        : ""}
                      Uploaded {formatShortTime(uploadedAt)}
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => openDocumentAt(doc.document_id, "preview")}
                      >
                        <PreviewIcon className="h-3.5 w-3.5" />
                        Pages
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => openDocumentAt(doc.document_id, "chunks")}
                      >
                        <ChunksIcon className="h-3.5 w-3.5" />
                        Chunks
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() =>
                          openDocumentAt(doc.document_id, "embeddings")
                        }
                      >
                        <EmbeddingsIcon className="h-3.5 w-3.5" />
                        Embed
                      </Button>
                      {indexing?.status === "indexed" && onRequestDeleteVectors && (
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() =>
                            onRequestDeleteVectors(
                              doc.document_id,
                              doc.metadata?.title || doc.filename
                            )
                          }
                        >
                          Delete Vectors
                        </Button>
                      )}
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
