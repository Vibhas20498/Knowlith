import { useState } from "react";
import Badge from "./ui/Badge";
import Button from "./ui/Button";
import Card from "./ui/Card";
import { ArrowRightIcon, ChunksIcon } from "./ui/Icons";
import { formatFileSize } from "../utils/formatters";

const STATUS_BADGES = {
  completed: { label: "Completed Extraction", tone: "lime" },
  partial: { label: "Partial Extraction", tone: "coral" },
  no_text_extracted: { label: "No Extractable Text", tone: "coral" },
};

export default function DocumentPreview({
  documentData,
  chunkingResult,
  isChunking,
  chunkError,
  onGenerateChunks,
  onOpenChunksView,
  onOpenUploadAnother,
}) {
  const pages = documentData.pages || [];
  const [expandedPages, setExpandedPages] = useState(() => {
    const firstReadable = pages.find((page) => page.has_text);
    const defaultPage = firstReadable
      ? firstReadable.page_number
      : pages[0]?.page_number;
    return defaultPage ? { [defaultPage]: true } : {};
  });
  const [activeNavPage, setActiveNavPage] = useState(() => {
    const firstReadable = pages.find((page) => page.has_text);
    return firstReadable ? firstReadable.page_number : pages[0]?.page_number ?? 1;
  });

  const statusMeta =
    STATUS_BADGES[documentData.extraction_status] || STATUS_BADGES.completed;
  const displayTitle = documentData.metadata?.title || documentData.filename;

  const togglePage = (pageNumber) => {
    setActiveNavPage(pageNumber);
    setExpandedPages((prev) => ({
      ...prev,
      [pageNumber]: !prev[pageNumber],
    }));
  };

  const jumpToPage = (pageNumber) => {
    setActiveNavPage(pageNumber);
    setExpandedPages((prev) => ({
      ...prev,
      [pageNumber]: true,
    }));
    const el = document.getElementById(`knowlith-page-${pageNumber}`);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  const expandAll = () => {
    const next = {};
    for (const page of pages) {
      next[page.page_number] = true;
    }
    setExpandedPages(next);
  };

  const collapseAll = () => {
    setExpandedPages({});
  };

  return (
    <div className="space-y-6">
      {/* Document Summary Header */}
      <Card className="p-6">
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2.5">
                <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>
                <span className="font-mono text-[11px] text-[#757285]">
                  ID: {documentData.document_id}
                </span>
              </div>

              <h2 className="mt-3 font-display text-2xl font-bold tracking-tight text-[#111118]">
                {displayTitle}
              </h2>
              {documentData.metadata?.title && (
                <p className="mt-0.5 font-mono text-xs text-[#757285]">
                  File: {documentData.filename}
                </p>
              )}
            </div>

            <div className="flex shrink-0 flex-wrap items-center gap-2">
              <Button
                variant="primary"
                size="sm"
                onClick={onGenerateChunks}
                disabled={isChunking}
              >
                <ChunksIcon className="h-3.5 w-3.5" />
                {isChunking
                  ? "Generating Chunks..."
                  : chunkingResult
                    ? "Regenerate Chunks"
                    : "Generate Text Chunks"}
              </Button>
              {chunkingResult && onOpenChunksView && (
                <Button variant="lime" size="sm" onClick={onOpenChunksView}>
                  Explore {chunkingResult.total_chunks} Chunks
                  <ArrowRightIcon className="h-3.5 w-3.5" />
                </Button>
              )}
              <Button
                variant="secondary"
                size="sm"
                onClick={onOpenUploadAnother}
                disabled={isChunking}
              >
                Upload Another
              </Button>
            </div>
          </div>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
            <div className="font-mono text-[11px] text-[#757285]">Total Pages</div>
            <div className="mt-0.5 font-display text-base font-semibold text-[#111118]">
              {documentData.total_pages}
            </div>
          </div>
          <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
            <div className="font-mono text-[11px] text-[#757285]">File Size</div>
            <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
              {formatFileSize(documentData.file_size)}
            </div>
          </div>
          <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
            <div className="font-mono text-[11px] text-[#757285]">Author</div>
            <div className="mt-0.5 break-words text-sm font-semibold text-[#111118]">
              {documentData.metadata?.author || "Not specified"}
            </div>
          </div>
          <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
            <div className="font-mono text-[11px] text-[#757285]">Subject</div>
            <div className="mt-0.5 break-words text-sm font-semibold text-[#111118]">
              {documentData.metadata?.subject || "Not specified"}
            </div>
          </div>
        </div>

        {documentData.warnings?.length > 0 && (
          <div className="mt-4 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]">
            {documentData.warnings.map((warning) => (
              <p key={warning}>{warning}</p>
            ))}
          </div>
        )}

        {chunkError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]"
          >
            {chunkError}
          </div>
        )}
      </Card>

      {/* Split Page Navigator & Editorial Reading View */}
      <div className="grid gap-6 lg:grid-cols-12">
        <aside className="lg:col-span-3">
          <Card className="p-4 lg:sticky lg:top-24">
            <div className="flex items-center justify-between border-b border-[#E5DFD3] pb-2.5">
              <span className="font-mono text-[11px] font-semibold text-[#111118] uppercase">
                Page Index
              </span>
              <span className="font-mono text-[11px] text-[#757285]">
                {pages.length}p
              </span>
            </div>

            <div className="mt-3 flex max-h-80 flex-wrap gap-1.5 overflow-y-auto lg:flex-col lg:gap-1">
              {pages.map((page) => {
                const isSelected = activeNavPage === page.page_number;
                return (
                  <button
                    key={page.page_number}
                    type="button"
                    onClick={() => jumpToPage(page.page_number)}
                    className={`flex items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                      isSelected
                        ? "bg-[#111118] font-medium text-[#FAF8F4]"
                        : "text-[#454354] hover:bg-[#F3EFE7] hover:text-[#111118]"
                    }`}
                  >
                    <span className="flex items-center gap-2">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          page.has_text ? "bg-[#B8F230]" : "bg-[#FF5A3C]"
                        }`}
                      />
                      Page {page.page_number}
                    </span>
                    <span className="hidden font-mono text-[10px] opacity-75 lg:inline">
                      {page.has_text ? `${page.character_count}c` : "OCR"}
                    </span>
                  </button>
                );
              })}
            </div>
          </Card>
        </aside>

        <section className="lg:col-span-9">
          <Card className="overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5DFD3] bg-[#FAF8F4]/70 px-6 py-4">
              <div>
                <h3 className="font-display text-base font-semibold text-[#111118]">
                  Extracted Text by Page
                </h3>
                <p className="text-xs text-[#454354]">{documentData.message}</p>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="secondary" size="sm" onClick={expandAll}>
                  Expand All
                </Button>
                <Button variant="secondary" size="sm" onClick={collapseAll}>
                  Collapse All
                </Button>
              </div>
            </div>

            <div className="divide-y divide-[#E5DFD3]">
              {pages.map((page) => {
                const isExpanded = Boolean(expandedPages[page.page_number]);
                return (
                  <div
                    key={page.page_number}
                    id={`knowlith-page-${page.page_number}`}
                  >
                    <button
                      type="button"
                      onClick={() => togglePage(page.page_number)}
                      aria-expanded={isExpanded}
                      className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left transition hover:bg-[#FAF8F4]"
                    >
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span className="font-display text-sm font-semibold text-[#111118]">
                          Page {page.page_number}
                        </span>
                        {page.has_text ? (
                          <Badge tone="neutral" className="font-mono">
                            {page.character_count.toLocaleString()} chars
                          </Badge>
                        ) : (
                          <Badge tone="coral">No extractable text (OCR unsupported)</Badge>
                        )}
                      </div>

                      <span className="font-mono text-xs font-medium text-[#632BFF]">
                        {isExpanded ? "Collapse" : "Expand"}
                      </span>
                    </button>

                    {isExpanded && (
                      <div className="border-t border-[#E5DFD3]/70 bg-[#FAF8F4]/60 px-6 py-5">
                        {page.has_text ? (
                          <pre className="max-h-[30rem] max-w-[72ch] overflow-y-auto whitespace-pre-wrap font-sans text-[14.5px] leading-[1.75] text-[#24232E]">
                            {page.text}
                          </pre>
                        ) : (
                          <p className="text-sm font-medium text-[#B82D14]">
                            {page.note ||
                              "No extractable text was found on this page. Scanned PDFs require OCR, which is not yet supported."}
                          </p>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </Card>
        </section>
      </div>
    </div>
  );
}
