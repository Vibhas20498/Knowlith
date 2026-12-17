import { useMemo, useState } from "react";
import Badge from "./ui/Badge";
import Button from "./ui/Button";
import Card from "./ui/Card";
import { ArrowRightIcon, EmbeddingsIcon } from "./ui/Icons";
import Input from "./ui/Input";
import { formatPageRange } from "../utils/formatters";

export default function ChunksViewer({
  chunkingResult,
  embeddingResult,
  isEmbedding,
  onGenerateEmbeddings,
  onOpenEmbeddingsView,
}) {
  const chunks = chunkingResult?.chunks || [];
  const [searchQuery, setSearchQuery] = useState("");
  const [sectionFilter, setSectionFilter] = useState("all");
  const [expandedChunks, setExpandedChunks] = useState(() =>
    chunks.length > 0 ? { [chunks[0].chunk_id]: true } : {}
  );

  const detectedSections = useMemo(() => {
    const unique = new Set();
    let hasUnknown = false;
    for (const chunk of chunks) {
      if (chunk.section) {
        unique.add(chunk.section);
      } else {
        hasUnknown = true;
      }
    }
    return { list: Array.from(unique), hasUnknown };
  }, [chunks]);

  const filteredChunks = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return chunks.filter((chunk) => {
      if (sectionFilter === "__unspecified" && chunk.section !== null) {
        return false;
      }
      if (
        sectionFilter !== "all" &&
        sectionFilter !== "__unspecified" &&
        chunk.section !== sectionFilter
      ) {
        return false;
      }
      if (!q) return true;
      return (
        chunk.text.toLowerCase().includes(q) ||
        (chunk.section && chunk.section.toLowerCase().includes(q)) ||
        String(chunk.chunk_index + 1).includes(q)
      );
    });
  }, [chunks, searchQuery, sectionFilter]);

  const toggleChunk = (chunkId) => {
    setExpandedChunks((prev) => ({
      ...prev,
      [chunkId]: !prev[chunkId],
    }));
  };

  const expandAll = () => {
    const next = {};
    for (const chunk of filteredChunks) {
      next[chunk.chunk_id] = true;
    }
    setExpandedChunks(next);
  };

  const collapseAll = () => {
    setExpandedChunks({});
  };

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <Badge tone="sky" className="font-mono">
                {chunkingResult.total_chunks} total chunks
              </Badge>
              <Badge tone="neutral" className="font-mono">
                {chunkingResult.chunk_size}t max · {chunkingResult.chunk_overlap}t overlap
              </Badge>
            </div>
            <h2 className="mt-2.5 font-display text-xl font-bold text-[#111118]">
              {chunkingResult.filename}
            </h2>
            <p className="mt-1 text-xs text-[#454354]">{chunkingResult.message}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {chunkingResult.total_chunks > 0 && onGenerateEmbeddings && (
              <Button
                variant="primary"
                size="md"
                onClick={onGenerateEmbeddings}
                disabled={isEmbedding}
              >
                <EmbeddingsIcon className="h-4 w-4" />
                {isEmbedding
                  ? "Generating Embeddings..."
                  : embeddingResult
                    ? "Regenerate Embeddings"
                    : "Generate Embeddings"}
              </Button>
            )}
            {embeddingResult && onOpenEmbeddingsView && (
              <Button variant="lime" size="md" onClick={onOpenEmbeddingsView}>
                Inspect Embeddings
                <ArrowRightIcon className="h-4 w-4" />
              </Button>
            )}
          </div>
        </div>

        {chunks.length > 0 && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[#E5DFD3] pt-4">
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setSectionFilter("all")}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                  sectionFilter === "all"
                    ? "border-[#632BFF] bg-[#EFE9FF] text-[#4C1FD4]"
                    : "border-[#E5DFD3] bg-[#FAF8F4] text-[#454354] hover:border-[#D2C9B8]"
                }`}
              >
                All ({chunks.length})
              </button>
              {detectedSections.list.map((sec) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => setSectionFilter(sec)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                    sectionFilter === sec
                      ? "border-[#632BFF] bg-[#EFE9FF] text-[#4C1FD4]"
                      : "border-[#E5DFD3] bg-[#FAF8F4] text-[#454354] hover:border-[#D2C9B8]"
                  }`}
                >
                  {sec}
                </button>
              ))}
              {detectedSections.hasUnknown && detectedSections.list.length > 0 && (
                <button
                  type="button"
                  onClick={() => setSectionFilter("__unspecified")}
                  className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                    sectionFilter === "__unspecified"
                      ? "border-[#632BFF] bg-[#EFE9FF] text-[#4C1FD4]"
                      : "border-[#E5DFD3] bg-[#FAF8F4] text-[#454354] hover:border-[#D2C9B8]"
                  }`}
                >
                  Unspecified
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onClear={() => setSearchQuery("")}
                placeholder="Filter chunk text..."
                className="w-52"
              />
              <Button variant="secondary" size="sm" onClick={expandAll}>
                Expand All
              </Button>
              <Button variant="secondary" size="sm" onClick={collapseAll}>
                Collapse All
              </Button>
            </div>
          </div>
        )}
      </Card>

      {chunks.length === 0 ? (
        <Card className="px-6 py-10 text-center">
          <p className="text-sm text-[#454354]">
            No text chunks were generated because this document contains no extractable text.
          </p>
        </Card>
      ) : filteredChunks.length === 0 ? (
        <Card className="px-6 py-10 text-center">
          <p className="text-sm text-[#454354]">
            No chunks match your current filter.
          </p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => {
              setSearchQuery("");
              setSectionFilter("all");
            }}
          >
            Clear Filters
          </Button>
        </Card>
      ) : (
        <div className="space-y-3">
          {filteredChunks.map((chunk) => {
            const isExpanded = Boolean(expandedChunks[chunk.chunk_id]);
            const previewSnippet =
              chunk.text.length > 180
                ? `${chunk.text.slice(0, 180).trim()}...`
                : chunk.text;

            return (
              <Card key={chunk.chunk_id} className="overflow-hidden">
                <button
                  type="button"
                  onClick={() => toggleChunk(chunk.chunk_id)}
                  aria-expanded={isExpanded}
                  className="flex w-full items-start justify-between gap-4 px-5 py-4 text-left transition hover:bg-[#FAF8F4]"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded-lg bg-[#111118] px-2.5 py-0.5 font-mono text-xs font-semibold text-[#B8F230]">
                        Chunk #{String(chunk.chunk_index + 1).padStart(2, "0")}
                      </span>

                      <Badge tone="sky" className="font-mono">
                        {formatPageRange(chunk)}
                      </Badge>

                      <Badge tone="neutral" className="font-mono">
                        {chunk.token_count} tokens
                      </Badge>

                      {chunk.section ? (
                        <Badge tone="violet">{chunk.section}</Badge>
                      ) : (
                        <Badge tone="neutral">Section unknown</Badge>
                      )}
                    </div>

                    {!isExpanded && (
                      <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-[#454354]">
                        {previewSnippet}
                      </p>
                    )}
                  </div>

                  <span className="shrink-0 font-mono text-xs font-medium text-[#632BFF]">
                    {isExpanded ? "Collapse" : "Read Chunk"}
                  </span>
                </button>

                {isExpanded && (
                  <div className="border-t border-[#E5DFD3] bg-[#FAF8F4]/70 px-5 py-4">
                    {/* Source Page Provenance Strip */}
                    <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#E5DFD3] bg-white px-3.5 py-2 font-mono text-[11px] text-[#454354]">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-[#111118]">
                          Source Provenance:
                        </span>
                        {chunk.source_pages.map((p) => (
                          <span
                            key={p}
                            className="rounded-md bg-[#E8F6FE] px-2 py-0.5 text-[#0369A1]"
                          >
                            p.{p}
                          </span>
                        ))}
                      </div>
                      <span className="truncate text-[#757285]">
                        ID: {chunk.chunk_id}
                      </span>
                    </div>

                    <pre className="max-h-96 max-w-[74ch] overflow-y-auto whitespace-pre-wrap font-sans text-[14px] leading-[1.7] text-[#111118]">
                      {chunk.text}
                    </pre>
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
