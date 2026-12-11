import { useState } from "react";
import { formatFileSize } from "./PdfDropzone";

const STATUS_STYLES = {
  completed: {
    label: "Completed",
    badgeClass: "border-emerald-200 bg-emerald-50 text-emerald-700",
  },
  partial: {
    label: "Partial Extraction",
    badgeClass: "border-amber-200 bg-amber-50 text-amber-700",
  },
  no_text_extracted: {
    label: "No Extractable Text",
    badgeClass: "border-amber-200 bg-amber-50 text-amber-700",
  },
};

export default function DocumentPreview({ documentData, onUploadAnother }) {
  const pages = documentData.pages || [];
  const [expandedPages, setExpandedPages] = useState(() => {
    const firstReadable = pages.find((page) => page.has_text);
    const defaultPage = firstReadable ? firstReadable.page_number : pages[0]?.page_number;
    return defaultPage ? { [defaultPage]: true } : {};
  });

  const statusMeta =
    STATUS_STYLES[documentData.extraction_status] || STATUS_STYLES.completed;

  const displayTitle = documentData.metadata?.title || documentData.filename;

  const togglePage = (pageNumber) => {
    setExpandedPages((prev) => ({
      ...prev,
      [pageNumber]: !prev[pageNumber],
    }));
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
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${statusMeta.badgeClass}`}
              >
                {statusMeta.label}
              </span>
              <span className="text-xs text-slate-500">
                ID: <code className="text-slate-700">{documentData.document_id}</code>
              </span>
            </div>

            <h2 className="mt-2.5 text-xl font-semibold tracking-tight text-slate-900">
              {displayTitle}
            </h2>
            {documentData.metadata?.title && (
              <p className="mt-0.5 text-xs text-slate-500">
                File: {documentData.filename}
              </p>
            )}
          </div>

          <button
            type="button"
            onClick={onUploadAnother}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-slate-50"
          >
            Upload Another PDF
          </button>
        </div>

        <div className="mt-5 grid gap-3 sm:grid-cols-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
            <div className="text-xs text-slate-500">Total Pages</div>
            <div className="mt-0.5 text-sm font-semibold text-slate-900">
              {documentData.total_pages}
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
            <div className="text-xs text-slate-500">File Size</div>
            <div className="mt-0.5 text-sm font-semibold text-slate-900">
              {formatFileSize(documentData.file_size)}
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
            <div className="text-xs text-slate-500">Author</div>
            <div className="mt-0.5 truncate text-sm font-semibold text-slate-900">
              {documentData.metadata?.author || "Not specified"}
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
            <div className="text-xs text-slate-500">Subject</div>
            <div className="mt-0.5 truncate text-sm font-semibold text-slate-900">
              {documentData.metadata?.subject || "Not specified"}
            </div>
          </div>
        </div>

        {documentData.warnings?.length > 0 && (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
            {documentData.warnings.map((warning) => (
              <p key={warning}>{warning}</p>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">
              Extracted Text by Page
            </h3>
            <p className="text-xs text-slate-500">{documentData.message}</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={expandAll}
              className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Expand All
            </button>
            <button
              type="button"
              onClick={collapseAll}
              className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Collapse All
            </button>
          </div>
        </div>

        <div className="divide-y divide-slate-200">
          {pages.map((page) => {
            const isExpanded = Boolean(expandedPages[page.page_number]);
            return (
              <div key={page.page_number}>
                <button
                  type="button"
                  onClick={() => togglePage(page.page_number)}
                  aria-expanded={isExpanded}
                  className="flex w-full items-center justify-between gap-4 px-6 py-3.5 text-left transition hover:bg-slate-50"
                >
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-medium text-slate-900">
                      Page {page.page_number}
                    </span>
                    {page.has_text ? (
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-600">
                        {page.character_count.toLocaleString()} chars
                      </span>
                    ) : (
                      <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                        No extractable text
                      </span>
                    )}
                  </div>

                  <span className="text-xs font-medium text-indigo-600">
                    {isExpanded ? "Hide" : "Show"}
                  </span>
                </button>

                {isExpanded && (
                  <div className="border-t border-slate-100 bg-slate-50/70 px-6 py-4">
                    {page.has_text ? (
                      <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-800">
                        {page.text}
                      </pre>
                    ) : (
                      <p className="text-sm text-amber-800">
                        {page.note ||
                          "No extractable text was found on this page. OCR is not yet supported."}
                      </p>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
