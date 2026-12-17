import { useMemo, useState } from "react";
import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import Dropdown from "../components/ui/Dropdown";
import EmptyState from "../components/ui/EmptyState";
import {
  CloseIcon,
  DocumentIcon,
  PreviewIcon,
  RefreshIcon,
  SearchIcon,
} from "../components/ui/Icons";
import { advancedRetrievalSearch } from "../services/api";
import { formatPageRange } from "../utils/formatters";

const TOP_K_OPTIONS = [
  { value: 3, label: "Top 3 passages" },
  { value: 5, label: "Top 5 passages" },
  { value: 10, label: "Top 10 passages" },
  { value: 20, label: "Top 20 passages" },
];

const CONTEXT_LIMIT_OPTIONS = [
  { value: 0, label: "No token limit" },
  { value: 1500, label: "1,500 tokens" },
  { value: 3000, label: "3,000 tokens" },
  { value: 6000, label: "6,000 tokens" },
];

const STANDARD_SECTIONS = [
  "Abstract",
  "Introduction",
  "Related Work",
  "Literature Review",
  "Methodology",
  "Results",
  "Discussion",
  "Limitations",
  "Conclusion",
  "References",
];

function formatModeLabel(mode) {
  if (mode === "hybrid") return "Hybrid (Dense + BM25 + RRF)";
  if (mode === "dense") return "Semantic Only (Dense Qdrant)";
  if (mode === "bm25") return "Lexical Only (BM25 FTS5)";
  return mode || "Hybrid";
}

export default function SemanticSearchPage({
  documents,
  vectorStoreStatus,
  retrievalStatus,
  isReconcilingIndexes = false,
  onRefreshVectorStatus,
  onReconcileIndexes,
  onSelectDocument,
  onNavigate,
}) {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(5);
  const [enableHybrid, setEnableHybrid] = useState(true);
  const [enableReranking, setEnableReranking] = useState(false);
  const [selectedDocFilter, setSelectedDocFilter] = useState("__all");
  const [sectionFilter, setSectionFilter] = useState("");
  const [startPageInput, setStartPageInput] = useState("");
  const [endPageInput, setEndPageInput] = useState("");
  const [maxContextTokens, setMaxContextTokens] = useState(0);

  const [isSearching, setIsSearching] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [searchResponse, setSearchResponse] = useState(null);

  const docFilterOptions = [
    { value: "__all", label: "All indexed documents" },
    ...documents.map((d) => ({
      value: d.document.document_id,
      label: d.document.metadata?.title || d.document.filename,
    })),
  ];

  const sectionSuggestions = useMemo(() => {
    const detected = new Set(STANDARD_SECTIONS);
    for (const entry of documents) {
      for (const chunk of entry.chunking?.chunks || []) {
        if (chunk.section) {
          detected.add(chunk.section);
        }
      }
    }
    return Array.from(detected);
  }, [documents]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setSearchError("Enter a natural-language research query before searching.");
      return;
    }

    const parsedStart =
      startPageInput.trim() === "" ? null : Number.parseInt(startPageInput, 10);
    const parsedEnd =
      endPageInput.trim() === "" ? null : Number.parseInt(endPageInput, 10);

    if (
      parsedStart !== null &&
      (Number.isNaN(parsedStart) || parsedStart < 1)
    ) {
      setSearchError("Start page must be a whole number >= 1.");
      return;
    }
    if (parsedEnd !== null && (Number.isNaN(parsedEnd) || parsedEnd < 1)) {
      setSearchError("End page must be a whole number >= 1.");
      return;
    }
    if (parsedStart !== null && parsedEnd !== null && parsedStart > parsedEnd) {
      setSearchError("Start page cannot be greater than end page.");
      return;
    }

    setIsSearching(true);
    setSearchError("");

    try {
      const response = await advancedRetrievalSearch({
        query: trimmed,
        topK,
        candidateK: Math.max(20, topK * 4),
        documentId: selectedDocFilter === "__all" ? null : selectedDocFilter,
        section: sectionFilter.trim() || null,
        startPage: parsedStart,
        endPage: parsedEnd,
        enableReranking,
        enableHybrid,
        maxContextTokens: maxContextTokens > 0 ? maxContextTokens : null,
      });
      setSearchResponse(response);
    } catch (err) {
      setSearchError(err.message || "Retrieval search failed.");
    } finally {
      setIsSearching(false);
    }
  };

  const resetFilters = () => {
    setSelectedDocFilter("__all");
    setSectionFilter("");
    setStartPageInput("");
    setEndPageInput("");
    setMaxContextTokens(0);
  };

  const hasActiveFilters =
    selectedDocFilter !== "__all" ||
    sectionFilter.trim() !== "" ||
    startPageInput.trim() !== "" ||
    endPageInput.trim() !== "" ||
    maxContextTokens > 0;

  const sessionDocIds = new Set(documents.map((d) => d.document.document_id));
  const densePoints =
    retrievalStatus?.qdrant_total_points ?? vectorStoreStatus?.total_points ?? 0;
  const lexicalChunks = retrievalStatus?.indexed_lexical_chunks ?? 0;
  const denseReady =
    retrievalStatus?.dense_available ?? Boolean(vectorStoreStatus?.connected);
  const bm25Ready = retrievalStatus?.bm25_available ?? false;
  const indexesInSync = retrievalStatus?.indexes_in_sync ?? true;

  return (
    <div className="space-y-6">
      {/* Live Retrieval Infrastructure Strip */}
      <Card className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <Badge tone={denseReady ? "lime" : "coral"}>
              {denseReady ? "Qdrant Connected" : "Qdrant Offline"}
            </Badge>
            <Badge tone={bm25Ready ? "sky" : "coral"}>
              {bm25Ready ? `BM25 FTS5 (${lexicalChunks} chunks)` : "BM25 Offline"}
            </Badge>
            <Badge tone="neutral" className="font-mono">
              {densePoints} vector{densePoints === 1 ? "" : "s"} ·{" "}
              {retrievalStatus?.qdrant_vector_dimension ||
                vectorStoreStatus?.vector_dimension ||
                384}
              d {retrievalStatus?.qdrant_distance_metric || "COSINE"}
            </Badge>
            {retrievalStatus && (
              <Badge tone={indexesInSync ? "lime" : "coral"}>
                {indexesInSync ? "Indexes In Sync" : "Index Drift Detected"}
              </Badge>
            )}
            <Badge tone={retrievalStatus?.reranker_loaded ? "violet" : "neutral"}>
              {retrievalStatus?.reranker_loaded
                ? "Cross-Encoder Loaded"
                : "Cross-Encoder On Demand"}
            </Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {retrievalStatus && !indexesInSync && onReconcileIndexes && (
              <Button
                variant="secondary"
                size="sm"
                onClick={onReconcileIndexes}
                disabled={isReconcilingIndexes}
              >
                {isReconcilingIndexes ? "Reconciling..." : "Reconcile Indexes"}
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={onRefreshVectorStatus}
              aria-label="Refresh retrieval engine status"
            >
              <RefreshIcon className="h-3.5 w-3.5" />
              Refresh Status
            </Button>
          </div>
        </div>
        {(retrievalStatus?.message || vectorStoreStatus?.message) && (
          <p className="mt-2.5 text-xs text-[#454354]">
            {retrievalStatus?.message || vectorStoreStatus?.message}
          </p>
        )}
      </Card>

      {/* Search Bar & Hybrid Controls */}
      <Card className="p-6">
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <label
                htmlFor="kw-semantic-query"
                className="block font-display text-base font-semibold text-[#111118]"
              >
                Hybrid Research Retrieval Engine
              </label>
              <p className="mt-0.5 text-xs text-[#454354]">
                Combines dense{" "}
                <code className="font-mono text-[#632BFF]">BAAI/bge-small-en-v1.5</code>{" "}
                similarity in Qdrant with SQLite FTS5 BM25 keyword matching via{" "}
                <span className="font-medium text-[#111118]">
                  Reciprocal Rank Fusion (k={retrievalStatus?.rrf_k ?? 60})
                </span>
                .
              </p>
            </div>

            {/* Mode & Reranker Toggles */}
            <div className="flex flex-wrap items-center gap-2">
              <div
                role="group"
                aria-label="Retrieval mode"
                className="inline-flex rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] p-0.5"
              >
                <button
                  type="button"
                  onClick={() => setEnableHybrid(true)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    enableHybrid
                      ? "bg-[#111118] text-white shadow-xs"
                      : "text-[#454354] hover:text-[#111118]"
                  }`}
                >
                  Hybrid (RRF)
                </button>
                <button
                  type="button"
                  onClick={() => setEnableHybrid(false)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    !enableHybrid
                      ? "bg-[#111118] text-white shadow-xs"
                      : "text-[#454354] hover:text-[#111118]"
                  }`}
                >
                  Semantic Only
                </button>
              </div>

              <label
                className={`inline-flex cursor-pointer items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-semibold transition select-none ${
                  enableReranking
                    ? "border-[#632BFF]/40 bg-[#F3EEFF] text-[#632BFF]"
                    : "border-[#E5DFD3] bg-[#FAF8F4] text-[#454354] hover:text-[#111118]"
                }`}
              >
                <input
                  type="checkbox"
                  checked={enableReranking}
                  onChange={(e) => setEnableReranking(e.target.checked)}
                  className="h-3.5 w-3.5 rounded accent-[#632BFF]"
                />
                Cross-Encoder Rerank
              </label>
            </div>
          </div>

          <div className="flex flex-col gap-3 lg:flex-row">
            <div className="relative flex-1">
              <SearchIcon className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-[#757285]" />
              <input
                id="kw-semantic-query"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="e.g., How does chunk overlap preserve context across page boundaries?"
                className="w-full rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] py-2.5 pr-9 pl-10 text-sm text-[#111118] placeholder:text-[#757285] transition focus:border-[#632BFF] focus:bg-white focus:ring-2 focus:ring-[#632BFF]/15 focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery("")}
                  aria-label="Clear search query"
                  className="absolute top-1/2 right-3 -translate-y-1/2 rounded-md p-1 text-[#757285] hover:bg-[#F3EFE7] hover:text-[#111118]"
                >
                  <CloseIcon className="h-3.5 w-3.5" />
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Dropdown
                value={topK}
                options={TOP_K_OPTIONS}
                onChange={setTopK}
                label="Result limit"
                className="w-40"
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                disabled={isSearching}
              >
                <SearchIcon className="h-4 w-4" />
                {isSearching
                  ? enableReranking
                    ? "Retrieving & Reranking..."
                    : "Searching..."
                  : "Search"}
              </Button>
            </div>
          </div>

          {/* Metadata & Context Filtering Row */}
          <div className="grid gap-3 border-t border-[#EAE4D7] pt-3.5 sm:grid-cols-2 lg:grid-cols-5">
            <div className="lg:col-span-2">
              <span className="mb-1 block font-mono text-[10px] font-semibold tracking-wider text-[#757285] uppercase">
                Document Filter
              </span>
              <Dropdown
                value={selectedDocFilter}
                options={docFilterOptions}
                onChange={setSelectedDocFilter}
                label="Filter by document"
                className="w-full"
              />
            </div>

            <div>
              <label
                htmlFor="kw-section-filter"
                className="mb-1 block font-mono text-[10px] font-semibold tracking-wider text-[#757285] uppercase"
              >
                Section Filter
              </label>
              <input
                id="kw-section-filter"
                type="text"
                list="kw-section-suggestions"
                value={sectionFilter}
                onChange={(e) => setSectionFilter(e.target.value)}
                placeholder="Any section (e.g. Methodology)"
                className="w-full rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3 py-1.5 text-xs text-[#111118] placeholder:text-[#757285] transition focus:border-[#632BFF] focus:bg-white focus:outline-none"
              />
              <datalist id="kw-section-suggestions">
                {sectionSuggestions.map((sec) => (
                  <option key={sec} value={sec} />
                ))}
              </datalist>
            </div>

            <div>
              <span className="mb-1 block font-mono text-[10px] font-semibold tracking-wider text-[#757285] uppercase">
                Page Range (Overlap)
              </span>
              <div className="flex items-center gap-1.5">
                <input
                  type="number"
                  min={1}
                  aria-label="Start page"
                  value={startPageInput}
                  onChange={(e) => setStartPageInput(e.target.value)}
                  placeholder="From p."
                  className="w-full rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-2.5 py-1.5 font-mono text-xs text-[#111118] placeholder:text-[#757285] transition focus:border-[#632BFF] focus:bg-white focus:outline-none"
                />
                <span className="text-xs text-[#757285]">–</span>
                <input
                  type="number"
                  min={1}
                  aria-label="End page"
                  value={endPageInput}
                  onChange={(e) => setEndPageInput(e.target.value)}
                  placeholder="To p."
                  className="w-full rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-2.5 py-1.5 font-mono text-xs text-[#111118] placeholder:text-[#757285] transition focus:border-[#632BFF] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <span className="mb-1 block font-mono text-[10px] font-semibold tracking-wider text-[#757285] uppercase">
                Context Token Budget
              </span>
              <Dropdown
                value={maxContextTokens}
                options={CONTEXT_LIMIT_OPTIONS}
                onChange={setMaxContextTokens}
                label="Context token budget"
                className="w-full"
              />
            </div>
          </div>

          {hasActiveFilters && (
            <div className="flex items-center justify-end">
              <button
                type="button"
                onClick={resetFilters}
                className="text-xs font-medium text-[#632BFF] hover:underline"
              >
                Reset all metadata filters
              </button>
            </div>
          )}
        </form>

        {searchError && (
          <div
            role="alert"
            className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]"
          >
            <span>{searchError}</span>
            {enableReranking && (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  setEnableReranking(false);
                  setSearchError("");
                }}
              >
                Disable Reranking & Use RRF
              </Button>
            )}
          </div>
        )}
      </Card>

      {/* Results Area */}
      {!searchResponse ? (
        densePoints === 0 && lexicalChunks === 0 ? (
          <EmptyState
            icon={<DocumentIcon className="h-6 w-6" />}
            title="No indexed research passages yet"
            description="Upload a PDF, generate chunks and embeddings, and click 'Index in Vector Database' to populate both Qdrant and BM25 lexical indexes."
            action={
              <Button variant="primary" size="md" onClick={() => onNavigate("documents")}>
                Open Documents Workspace
              </Button>
            }
          />
        ) : (
          <EmptyState
            icon={<SearchIcon className="h-6 w-6" />}
            title="Ask a research question or search exact terms"
            description="Knowlith runs parallel dense vector search and BM25 lexical matching, fuses them with Reciprocal Rank Fusion, and preserves exact section and page citations."
          />
        )
      ) : (
        <section aria-label="Retrieval results" className="space-y-4">
          {/* Compact Retrieval Diagnostics Panel */}
          <Card className="p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="violet">
                  {formatModeLabel(searchResponse.retrieval_mode)}
                </Badge>
                {searchResponse.reranking_enabled && (
                  <Badge tone="lime">Cross-Encoder Reranked</Badge>
                )}
              </div>
              <span className="font-mono text-xs text-[#757285]">
                {searchResponse.processing_time_ms.toFixed(1)} ms ·{" "}
                {searchResponse.context_tokens_used} context tokens
              </span>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              <div className="rounded-xl border border-[#EAE4D7] bg-[#FAF8F4] px-3 py-2">
                <p className="font-mono text-[10px] text-[#757285] uppercase">
                  Dense Candidates
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {searchResponse.dense_candidates_count}
                </p>
              </div>
              <div className="rounded-xl border border-[#EAE4D7] bg-[#FAF8F4] px-3 py-2">
                <p className="font-mono text-[10px] text-[#757285] uppercase">
                  BM25 Candidates
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {searchResponse.bm25_candidates_count}
                </p>
              </div>
              <div className="rounded-xl border border-[#EAE4D7] bg-[#FAF8F4] px-3 py-2">
                <p className="font-mono text-[10px] text-[#757285] uppercase">
                  Fused / Unique
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {searchResponse.fused_results_count}
                </p>
              </div>
              <div className="rounded-xl border border-[#EAE4D7] bg-[#FAF8F4] px-3 py-2">
                <p className="font-mono text-[10px] text-[#757285] uppercase">
                  Final Passages
                </p>
                <p className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {searchResponse.total_results}
                </p>
              </div>
            </div>
          </Card>

          {searchResponse.results.length === 0 ? (
            <EmptyState
              icon={<SearchIcon className="h-6 w-6" />}
              title="No matching passages found"
              description={searchResponse.message}
            />
          ) : (
            <div className="space-y-3.5">
              {searchResponse.results.map((item) => {
                const inCurrentSession = sessionDocIds.has(item.document_id);

                return (
                  <Card
                    key={`${item.document_id}-${item.chunk_id}`}
                    interactive
                    className="p-5"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-lg bg-[#111118] px-2.5 py-0.5 font-mono text-xs font-semibold text-[#B8F230]">
                          Rank #{item.final_rank}
                        </span>
                        <Badge tone="sky" className="font-mono">
                          {formatPageRange(item)}
                        </Badge>
                        {item.section ? (
                          <Badge tone="violet">{item.section}</Badge>
                        ) : (
                          <Badge tone="neutral">Section unknown</Badge>
                        )}
                        {item.retrieval_sources?.map((src) => (
                          <Badge
                            key={src}
                            tone={src === "dense" ? "lime" : "neutral"}
                            className="font-mono uppercase"
                          >
                            {src}
                          </Badge>
                        ))}
                      </div>

                      {inCurrentSession && (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            onSelectDocument(item.document_id);
                            onNavigate("preview");
                          }}
                        >
                          <PreviewIcon className="h-3.5 w-3.5" />
                          Inspect Paper
                        </Button>
                      )}
                    </div>

                    {/* Per-Stage Retrieval Scores */}
                    <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-xl border border-[#EAE4D7] bg-[#FAF8F4] px-3 py-1.5 font-mono text-[11px] text-[#454354]">
                      <span>
                        RRF:{" "}
                        <strong className="text-[#111118]">
                          {item.rrf_score.toFixed(5)}
                        </strong>
                      </span>
                      {item.dense_rank !== null && item.dense_rank !== undefined && (
                        <span>
                          Dense:{" "}
                          <strong className="text-[#111118]">
                            #{item.dense_rank}
                          </strong>
                          {item.dense_score !== null &&
                            item.dense_score !== undefined &&
                            ` (${item.dense_score.toFixed(4)})`}
                        </span>
                      )}
                      {item.bm25_rank !== null && item.bm25_rank !== undefined && (
                        <span>
                          BM25:{" "}
                          <strong className="text-[#111118]">
                            #{item.bm25_rank}
                          </strong>
                          {item.bm25_score !== null &&
                            item.bm25_score !== undefined &&
                            ` (${item.bm25_score.toFixed(3)})`}
                        </span>
                      )}
                      {item.reranker_score !== null &&
                        item.reranker_score !== undefined && (
                          <span>
                            Reranker:{" "}
                            <strong className="text-[#632BFF]">
                              {item.reranker_score.toFixed(4)}
                            </strong>
                          </span>
                        )}
                      <span>{item.token_count} tokens</span>
                    </div>

                    <div className="mt-3 flex flex-wrap items-center gap-2 font-mono text-xs text-[#757285]">
                      <span className="font-semibold text-[#111118]">
                        {item.filename}
                      </span>
                      <span>·</span>
                      <span>
                        Source pages:{" "}
                        {item.source_pages.map((p) => `p.${p}`).join(", ")}
                      </span>
                    </div>

                    <p className="mt-3 max-w-[78ch] whitespace-pre-wrap text-[14.5px] leading-[1.7] text-[#111118]">
                      {item.text}
                    </p>
                  </Card>
                );
              })}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
