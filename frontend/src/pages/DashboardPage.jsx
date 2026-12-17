import AnimatedNumber from "../components/ui/AnimatedNumber";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import EmptyState from "../components/ui/EmptyState";
import {
  ArrowRightIcon,
  ChunksIcon,
  DocumentIcon,
  EmbeddingsIcon,
  PreviewIcon,
  SearchIcon,
  UploadCloudIcon,
} from "../components/ui/Icons";
import { formatFileSize, formatShortTime } from "../utils/formatters";

export default function DashboardPage({
  documents,
  activeEntry,
  activities,
  vectorStoreStatus,
  onSelectDocument,
  onNavigate,
  onOpenQuickUpload,
}) {
  const totalDocuments = documents.length;
  const processedDocuments = documents.filter(
    (item) => item.document.extraction_status !== "no_text_extracted"
  ).length;
  const totalPages = documents.reduce(
    (sum, item) => sum + (item.document.total_pages || 0),
    0
  );
  const totalChunks = documents.reduce(
    (sum, item) => sum + (item.chunking?.total_chunks || 0),
    0
  );
  const storedVectors = vectorStoreStatus?.total_points ?? 0;

  const stats = [
    {
      label: "Total Documents",
      value: totalDocuments,
      hint: "Uploaded in session",
      tone: "neutral",
    },
    {
      label: "Processed Papers",
      value: processedDocuments,
      hint: "With extracted text",
      tone: "lime",
    },
    {
      label: "Research Pages",
      value: totalPages,
      hint: "Page-numbered text",
      tone: "sky",
    },
    {
      label: "Generated Chunks",
      value: totalChunks,
      hint: "800t / 120 overlap",
      tone: "violet",
    },
    {
      label: "Qdrant Vectors",
      value: storedVectors,
      hint: vectorStoreStatus?.connected
        ? `${vectorStoreStatus.mode} · ${vectorStoreStatus.collection_name}`
        : "Qdrant offline",
      tone: "coral",
    },
  ];

  const recentDocuments = [...documents].reverse().slice(0, 5);

  return (
    <div className="space-y-8">
      {/* Welcome / Quick Actions Hero Strip */}
      <section className="relative overflow-hidden rounded-3xl border border-[#E5DFD3] bg-white p-6 shadow-[var(--kw-shadow-sm)] sm:p-8">
        <div
          className="pointer-events-none absolute -top-24 -right-16 h-64 w-64 rounded-full opacity-55 blur-3xl"
          style={{
            background:
              "radial-gradient(circle, rgba(99,43,255,0.22) 0%, rgba(184,242,48,0.18) 55%, transparent 80%)",
          }}
          aria-hidden="true"
        />
        <div className="relative flex flex-wrap items-center justify-between gap-6">
          <div className="max-w-2xl">
            <Badge tone="violet">Active Research Workspace</Badge>
            <h2 className="mt-3 font-display text-2xl font-bold tracking-tight text-[#111118] sm:text-3xl">
              Understand Research. Connect Ideas.
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#454354]">
              Upload academic PDFs to inspect page-level extractions, split papers into
              section-aware chunks, and compute local 384-dimensional embeddings. All
              metrics below reflect genuine session data.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button variant="primary" size="md" onClick={onOpenQuickUpload}>
              <UploadCloudIcon className="h-4 w-4" />
              Upload PDF
            </Button>
            {activeEntry && (
              <>
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => onNavigate("preview")}
                >
                  <PreviewIcon className="h-4 w-4" />
                  Inspect Preview
                </Button>
                <Button
                  variant="secondary"
                  size="md"
                  onClick={() => onNavigate("chunks")}
                >
                  <ChunksIcon className="h-4 w-4" />
                  Chunks
                </Button>
              </>
            )}
          </div>
        </div>
      </section>

      {/* Genuine Session Statistics */}
      <section aria-label="Session document statistics">
        <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-5">
          {stats.map((stat, idx) => (
            <Card
              key={stat.label}
              interactive
              className={`p-5 ${
                idx === stats.length - 1 ? "col-span-2 md:col-span-1" : ""
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-[#454354]">
                  {stat.label}
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    stat.tone === "lime"
                      ? "bg-[#8BD000]"
                      : stat.tone === "sky"
                        ? "bg-[#0EA5E9]"
                        : stat.tone === "violet"
                          ? "bg-[#632BFF]"
                          : stat.tone === "coral"
                            ? "bg-[#FF5A3C]"
                            : "bg-[#111118]"
                  }`}
                />
              </div>
              <div className="mt-2.5 font-display text-3xl font-bold tracking-tight text-[#111118]">
                <AnimatedNumber value={stat.value} />
              </div>
              <p className="mt-1 font-mono text-[11px] text-[#757285]">
                {stat.hint}
              </p>
            </Card>
          ))}
        </div>
      </section>

      {/* Recent Papers & Activity */}
      <div className="grid gap-6 lg:grid-cols-12">
        <section aria-label="Recently uploaded papers" className="lg:col-span-7">
          <div className="mb-3.5 flex items-center justify-between">
            <h3 className="font-display text-base font-semibold text-[#111118]">
              Recently Uploaded Papers
            </h3>
            {documents.length > 0 && (
              <button
                type="button"
                onClick={() => onNavigate("documents")}
                className="inline-flex items-center gap-1 text-xs font-medium text-[#632BFF] hover:underline"
              >
                Manage All <ArrowRightIcon className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          {recentDocuments.length === 0 ? (
            <EmptyState
              icon={<DocumentIcon className="h-6 w-6" />}
              title="No research papers uploaded yet"
              description="Upload an academic PDF to extract page-numbered text, generate token-aware chunks, and compute embeddings."
              action={
                <Button variant="primary" size="md" onClick={onOpenQuickUpload}>
                  <UploadCloudIcon className="h-4 w-4" />
                  Upload Your First Paper
                </Button>
              }
            />
          ) : (
            <div className="space-y-3">
              {recentDocuments.map((item) => {
                const { document: doc, chunking, embeddings, uploadedAt } = item;
                const isSelected = activeEntry?.document.document_id === doc.document_id;
                return (
                  <Card
                    key={doc.document_id}
                    interactive
                    className={`p-4 ${
                      isSelected ? "border-[#632BFF] ring-2 ring-[#632BFF]/10" : ""
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone="neutral" className="font-mono">
                            PDF · {doc.total_pages}p
                          </Badge>
                          <Badge
                            tone={
                              doc.extraction_status === "completed"
                                ? "lime"
                                : "coral"
                            }
                          >
                            {doc.extraction_status === "completed"
                              ? "Extracted"
                              : doc.extraction_status === "partial"
                                ? "Partial OCR"
                                : "No Text"}
                          </Badge>
                          {chunking && (
                            <Badge tone="sky" className="font-mono">
                              {chunking.total_chunks} chunks
                            </Badge>
                          )}
                          {embeddings?.processing_status === "completed" && (
                            <Badge tone="violet" className="font-mono">
                              384d embedded
                            </Badge>
                          )}
                        </div>
                        <h4 className="mt-2 truncate font-display text-sm font-semibold text-[#111118]">
                          {doc.metadata?.title || doc.filename}
                        </h4>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-[#757285]">
                          {doc.filename} · {formatFileSize(doc.file_size)} · Uploaded{" "}
                          {formatShortTime(uploadedAt)}
                        </p>
                      </div>

                      <div className="flex items-center gap-1.5">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            onSelectDocument(doc.document_id);
                            onNavigate("preview");
                          }}
                        >
                          Open
                        </Button>
                      </div>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </section>

        <section aria-label="Recent activity and shortcuts" className="space-y-6 lg:col-span-5">
          <Card className="p-5">
            <h3 className="font-display text-base font-semibold text-[#111118]">
              Recent Session Activity
            </h3>
            {activities.length === 0 ? (
              <p className="mt-3 text-xs leading-relaxed text-[#757285]">
                No pipeline events recorded yet. Upload a PDF or run a chunk/embedding
                step to see live activity logs here.
              </p>
            ) : (
              <ul className="mt-4 space-y-3">
                {activities.slice(0, 6).map((act) => (
                  <li
                    key={act.id}
                    className="flex items-start gap-3 border-b border-[#F3EFE7] pb-3 last:border-0 last:pb-0"
                  >
                    <span
                      className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${
                        act.tone === "lime"
                          ? "bg-[#8BD000]"
                          : act.tone === "coral"
                            ? "bg-[#FF5A3C]"
                            : act.tone === "violet"
                              ? "bg-[#632BFF]"
                              : "bg-[#0EA5E9]"
                      }`}
                    />
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-[#111118]">
                        {act.message}
                      </p>
                      <p className="mt-0.5 font-mono text-[10px] text-[#757285]">
                        {formatShortTime(act.timestamp)}
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="p-5">
            <h3 className="font-display text-base font-semibold text-[#111118]">
              Workspace Shortcuts
            </h3>
            <div className="mt-3 grid grid-cols-2 gap-2.5">
              <button
                type="button"
                onClick={() => onNavigate("documents")}
                className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3 py-2.5 text-left text-xs font-medium text-[#111118] transition hover:border-[#632BFF]/40 hover:bg-[#EFE9FF]/50"
              >
                <DocumentIcon className="h-4 w-4 text-[#632BFF]" />
                Library
              </button>
              <button
                type="button"
                onClick={() => onNavigate("chunks")}
                className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3 py-2.5 text-left text-xs font-medium text-[#111118] transition hover:border-[#632BFF]/40 hover:bg-[#EFE9FF]/50"
              >
                <ChunksIcon className="h-4 w-4 text-[#0EA5E9]" />
                Chunks
              </button>
              <button
                type="button"
                onClick={() => onNavigate("embeddings")}
                className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3 py-2.5 text-left text-xs font-medium text-[#111118] transition hover:border-[#632BFF]/40 hover:bg-[#EFE9FF]/50"
              >
                <EmbeddingsIcon className="h-4 w-4 text-[#632BFF]" />
                Embeddings
              </button>
              <button
                type="button"
                onClick={() => onNavigate("search")}
                className="flex items-center gap-2 rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3 py-2.5 text-left text-xs font-medium text-[#111118] transition hover:border-[#632BFF]/40 hover:bg-[#EFE9FF]/50"
              >
                <SearchIcon className="h-4 w-4 text-[#FF5A3C]" />
                Semantic Search
              </button>
            </div>
          </Card>
        </section>
      </div>
    </div>
  );
}
