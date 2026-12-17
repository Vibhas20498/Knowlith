import { useState } from "react";
import Badge from "./ui/Badge";
import Button from "./ui/Button";
import Card from "./ui/Card";
import {
  ArrowRightIcon,
  EmbeddingsIcon,
  SearchIcon,
} from "./ui/Icons";
import VectorSpaceDiagram from "./visuals/VectorSpaceDiagram";
import { formatPageRange } from "../utils/formatters";

const STATUS_BADGES = {
  completed: { label: "Completed", tone: "lime" },
  no_chunks: { label: "No Chunks", tone: "coral" },
};

export default function EmbeddingsPanel({
  documentData,
  chunkingResult,
  embeddingResult,
  isEmbedding,
  embeddingError,
  indexingResult,
  isIndexing,
  indexingError,
  isDeletingVectors,
  vectorStoreStatus,
  onGenerateEmbeddings,
  onIndexVectors,
  onRequestDeleteVectors,
  onOpenSemanticSearch,
}) {
  const [showPreview, setShowPreview] = useState(false);
  const hasChunks = (chunkingResult?.total_chunks || 0) > 0;
  const canIndex =
    embeddingResult?.processing_status === "completed" &&
    embeddingResult.total_chunks_processed > 0;

  const statusMeta = embeddingResult
    ? STATUS_BADGES[embeddingResult.processing_status] || STATUS_BADGES.completed
    : null;

  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <div className="flex flex-wrap items-center gap-2.5">
              <Badge tone="violet" className="font-mono">
                BAAI/bge-small-en-v1.5 · 384d
              </Badge>
              {statusMeta && <Badge tone={statusMeta.tone}>{statusMeta.label}</Badge>}
            </div>

            <h2 className="mt-3 font-display text-xl font-bold text-[#111118]">
              {documentData.metadata?.title || documentData.filename}
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-[#454354]">
              Embeddings convert each text chunk into a unit-normalized 384-dimensional
              vector using local CPU inference—allowing Knowlith to compare semantic
              similarity rather than exact keyword overlap.
            </p>
          </div>

          <Button
            variant="primary"
            size="md"
            onClick={onGenerateEmbeddings}
            disabled={!hasChunks || isEmbedding}
          >
            <EmbeddingsIcon className="h-4 w-4" />
            {isEmbedding
              ? "Generating Embeddings..."
              : embeddingResult
                ? "Regenerate Embeddings"
                : "Generate Embeddings"}
          </Button>
        </div>

        {embeddingError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]"
          >
            {embeddingError}
          </div>
        )}

        {isEmbedding && (
          <div className="mt-4 rounded-xl border border-[#0EA5E9]/35 bg-[#E8F6FE] px-4 py-3 text-xs font-medium text-[#0369A1]">
            Computing normalized 384-dimensional embeddings locally on CPU. The first
            invocation may take a few seconds while loading{" "}
            <code className="font-semibold">BAAI/bge-small-en-v1.5</code>.
          </div>
        )}

        {embeddingResult && (
          <div className="mt-6 space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                <div className="font-mono text-[11px] text-[#757285]">Model</div>
                <div className="mt-0.5 truncate font-mono text-xs font-semibold text-[#111118]">
                  {embeddingResult.embedding_model}
                </div>
              </div>
              <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                <div className="font-mono text-[11px] text-[#757285]">Dimensions</div>
                <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {embeddingResult.embedding_dimension} dims
                </div>
              </div>
              <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                <div className="font-mono text-[11px] text-[#757285]">
                  Chunks Processed
                </div>
                <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {embeddingResult.total_chunks_processed}
                </div>
              </div>
              <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                <div className="font-mono text-[11px] text-[#757285]">
                  Processing Time
                </div>
                <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                  {embeddingResult.processing_time_ms.toFixed(1)} ms
                </div>
              </div>
              <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                <div className="font-mono text-[11px] text-[#757285]">
                  Runtime / Norm
                </div>
                <div className="mt-0.5 font-mono text-xs font-semibold text-[#111118]">
                  {embeddingResult.device.toUpperCase()} ·{" "}
                  {embeddingResult.normalized ? "L2 Unit" : "Raw"}
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#F3EFE7] pt-3 text-xs text-[#454354]">
              <span>{embeddingResult.message}</span>

              {embeddingResult.sample_vector_preview?.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowPreview((prev) => !prev)}
                  className="font-mono text-xs font-medium text-[#632BFF] hover:underline"
                >
                  {showPreview ? "Hide Technical Preview" : "Show Technical Preview"}
                </button>
              )}
            </div>

            {showPreview && embeddingResult.sample_vector_preview?.length > 0 && (
              <div className="rounded-xl border border-[#E5DFD3] bg-[#111118] px-4 py-3 font-mono text-xs text-[#FAF8F4]">
                <span className="text-[#B8F230]">
                  Chunk #1 Vector Prefix ({embeddingResult.sample_vector_preview.length} of{" "}
                  {embeddingResult.embedding_dimension} dims):
                </span>{" "}
                [{embeddingResult.sample_vector_preview.join(", ")}, ...]
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Qdrant Persistent Vector Indexing Panel */}
      {canIndex && (
        <Card className="p-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={vectorStoreStatus?.connected ? "lime" : "coral"}>
                  {vectorStoreStatus?.connected
                    ? `Qdrant Connected (${vectorStoreStatus.mode})`
                    : "Qdrant Unavailable"}
                </Badge>
                <Badge tone="neutral" className="font-mono">
                  Collection: {vectorStoreStatus?.collection_name || "knowlith_research"}
                </Badge>
                {indexingResult?.status === "indexed" && (
                  <Badge tone="sky">Indexed</Badge>
                )}
              </div>

              <h3 className="mt-3 font-display text-lg font-bold text-[#111118]">
                Persistent Qdrant Vector Indexing
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-[#454354]">
                Persist the generated 384-d embeddings and chunk metadata into Qdrant
                with deterministic UUIDs so semantic search survives server restarts
                without duplicating points.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                variant="ink"
                size="md"
                onClick={onIndexVectors}
                disabled={isIndexing || isDeletingVectors}
              >
                {isIndexing
                  ? "Indexing in Qdrant..."
                  : indexingResult?.status === "indexed"
                    ? "Re-index in Vector Database"
                    : "Index in Vector Database"}
              </Button>

              {indexingResult?.status === "indexed" && (
                <>
                  <Button
                    variant="lime"
                    size="md"
                    onClick={onOpenSemanticSearch}
                  >
                    <SearchIcon className="h-4 w-4" />
                    Semantic Search
                    <ArrowRightIcon className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="danger"
                    size="md"
                    onClick={onRequestDeleteVectors}
                    disabled={isDeletingVectors}
                  >
                    {isDeletingVectors ? "Deleting..." : "Delete Vectors"}
                  </Button>
                </>
              )}
            </div>
          </div>

          {indexingError && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]"
            >
              {indexingError}
            </div>
          )}

          {indexingResult && (
            <div className="mt-5 space-y-3">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
                <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                  <div className="font-mono text-[11px] text-[#757285]">Collection</div>
                  <div className="mt-0.5 truncate font-mono text-xs font-semibold text-[#111118]">
                    {indexingResult.collection_name}
                  </div>
                </div>
                <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                  <div className="font-mono text-[11px] text-[#757285]">Total Chunks</div>
                  <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                    {indexingResult.total_chunks}
                  </div>
                </div>
                <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                  <div className="font-mono text-[11px] text-[#757285]">
                    Indexed Chunks
                  </div>
                  <div className="mt-0.5 font-mono text-sm font-semibold text-[#142204]">
                    {indexingResult.indexed_chunks}
                  </div>
                </div>
                <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                  <div className="font-mono text-[11px] text-[#757285]">Status</div>
                  <div className="mt-0.5 font-mono text-xs font-semibold text-[#111118] uppercase">
                    {indexingResult.status}
                  </div>
                </div>
                <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
                  <div className="font-mono text-[11px] text-[#757285]">Duration</div>
                  <div className="mt-0.5 font-mono text-sm font-semibold text-[#111118]">
                    {indexingResult.processing_time_ms.toFixed(1)} ms
                  </div>
                </div>
              </div>
              <p className="text-xs text-[#454354]">{indexingResult.message}</p>
            </div>
          )}
        </Card>
      )}

      <VectorSpaceDiagram />

      {embeddingResult?.chunks?.length > 0 && (
        <Card className="overflow-hidden">
          <div className="border-b border-[#E5DFD3] bg-[#FAF8F4]/70 px-6 py-4">
            <h3 className="font-display text-base font-semibold text-[#111118]">
              Embedded Chunk Metadata Ledger
            </h3>
            <p className="text-xs text-[#454354]">
              384-dimensional vectors are stored in Qdrant upon indexing without
              bloating frontend responses.
            </p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#E5DFD3] bg-[#FAF8F4] font-mono text-[11px] text-[#757285] uppercase">
                <tr>
                  <th className="px-5 py-3">Chunk</th>
                  <th className="px-5 py-3">Source Pages</th>
                  <th className="px-5 py-3">Section</th>
                  <th className="px-5 py-3">Tokens</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#F3EFE7]">
                {embeddingResult.chunks.map((item) => (
                  <tr key={item.chunk_id} className="hover:bg-[#FAF8F4]">
                    <td className="px-5 py-3 font-mono font-semibold text-[#111118]">
                      #{String(item.chunk_index + 1).padStart(2, "0")}
                    </td>
                    <td className="px-5 py-3 font-mono text-[#0369A1]">
                      {formatPageRange(item)}
                    </td>
                    <td className="px-5 py-3 text-[#454354]">
                      {item.section || "Unspecified"}
                    </td>
                    <td className="px-5 py-3 font-mono text-[#454354]">
                      {item.token_count}
                    </td>
                    <td className="px-5 py-3">
                      <Badge
                        tone={indexingResult?.status === "indexed" ? "sky" : "lime"}
                        className="font-mono"
                      >
                        {indexingResult?.status === "indexed"
                          ? `${item.embedding_dimension}d · Indexed`
                          : `${item.embedding_dimension}d · Ready`}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}
