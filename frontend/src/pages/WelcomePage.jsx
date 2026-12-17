import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import {
  ArrowRightIcon,
  ChunksIcon,
  DocumentIcon,
  EmbeddingsIcon,
  KnowlithLogo,
  RefreshIcon,
  SparklesIcon,
} from "../components/ui/Icons";
import KnowledgeNetworkGraphic from "../components/visuals/KnowledgeNetworkGraphic";

const LIVE_ENGINES = [
  {
    step: "01",
    title: "Page-Faithful PDF Ingestion",
    description:
      "Validates PDF signatures, extracts metadata, and reads page-by-page text with PyMuPDF while flagging scanned pages honestly.",
    icon: DocumentIcon,
    badge: "Active",
    tone: "lime",
  },
  {
    step: "02",
    title: "Section-Aware Token Chunking",
    description:
      "Segments papers into overlapping 800-token windows preserving exact source page ranges and detected academic headings.",
    icon: ChunksIcon,
    badge: "Active",
    tone: "sky",
  },
  {
    step: "03",
    title: "Local 384-d Vector Embeddings",
    description:
      "Encodes chunks into L2-normalized vectors via BAAI/bge-small-en-v1.5 on CPU—ready for semantic retrieval.",
    icon: EmbeddingsIcon,
    badge: "Active",
    tone: "violet",
  },
];

export default function WelcomePage({
  healthState,
  onRecheckHealth,
  onEnterWorkspace,
  onStartUpload,
}) {
  const healthBadgeTone =
    healthState.status === "connected"
      ? "lime"
      : healthState.status === "error"
        ? "coral"
        : "sky";

  const healthLabel =
    healthState.status === "connected"
      ? `API Online · v${healthState.data?.version || "0.1.0"}`
      : healthState.status === "error"
        ? "API Offline"
        : "Checking API...";

  return (
    <div className="relative min-h-screen overflow-hidden bg-[#FAF8F4] text-[#111118]">
      {/* Strategic hero atmospheric gradient */}
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[520px] opacity-70"
        style={{
          background:
            "radial-gradient(ellipse 70% 55% at 72% 10%, rgba(99,43,255,0.12), transparent 70%), radial-gradient(ellipse 55% 45% at 15% 20%, rgba(14,165,233,0.09), transparent 65%)",
        }}
        aria-hidden="true"
      />

      <header className="relative z-10 border-b border-[#E5DFD3]/90 bg-[#FAF8F4]/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-8">
          <div className="flex items-center gap-3">
            <KnowlithLogo className="h-9 w-9 shrink-0" />
            <div>
              <span className="font-display block text-lg font-bold tracking-tight text-[#111118]">
                Knowlith
              </span>
              <span className="hidden font-mono text-[11px] text-[#757285] sm:block">
                Research Intelligence Platform
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 sm:gap-3">
            <Badge tone={healthBadgeTone} className="hidden font-mono sm:inline-flex">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  healthState.status === "connected"
                    ? "bg-[#142204]"
                    : healthState.status === "error"
                      ? "bg-[#FF5A3C]"
                      : "bg-[#0EA5E9] animate-pulse"
                }`}
              />
              {healthLabel}
            </Badge>
            <Button
              variant="ghost"
              size="sm"
              onClick={onRecheckHealth}
              aria-label="Refresh backend status"
              className="hidden sm:inline-flex"
            >
              <RefreshIcon className="h-3.5 w-3.5" />
            </Button>
            <Button variant="ink" size="md" onClick={onEnterWorkspace}>
              Enter Workspace
              <ArrowRightIcon className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </header>

      <main className="relative z-10 mx-auto max-w-7xl px-4 pt-12 pb-20 sm:px-8 sm:pt-16">
        <div className="grid items-center gap-12 lg:grid-cols-12 lg:gap-10">
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#632BFF]/20 bg-[#EFE9FF] px-3.5 py-1 text-xs font-medium text-[#4C1FD4]">
              <SparklesIcon className="h-3.5 w-3.5" />
              AI-Powered Research Intelligence &amp; Knowledge Synthesis
            </div>

            <h1 className="mt-6 font-display text-4xl leading-[1.06] font-bold tracking-tight text-[#111118] sm:text-5xl lg:text-[3.4rem]">
              Understand Research.{" "}
              <span className="bg-gradient-to-r from-[#632BFF] via-[#4C1FD4] to-[#0EA5E9] bg-clip-text text-transparent">
                Connect Ideas.
              </span>{" "}
              Discover Knowledge.
            </h1>

            <p className="mt-5 max-w-xl text-base leading-relaxed text-[#454354] sm:text-lg">
              Knowlith is an editorial-grade workspace for scholars, engineers, and
              research teams. Ingest academic PDFs, inspect page-accurate extractions,
              generate metadata-preserving chunks, and compute local semantic vectors.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3.5">
              <Button variant="primary" size="lg" onClick={onEnterWorkspace}>
                Enter Research Workspace
                <ArrowRightIcon className="h-4 w-4" />
              </Button>
              <Button variant="secondary" size="lg" onClick={onStartUpload}>
                Upload First PDF
              </Button>
            </div>

            <div className="mt-10 grid grid-cols-2 gap-4 border-t border-[#E5DFD3] pt-6 sm:grid-cols-3">
              <div>
                <div className="font-mono text-xs text-[#757285]">PDF &amp; Chunks</div>
                <div className="mt-1 font-display text-sm font-semibold text-[#111118]">
                  PyMuPDF · 800t Windows
                </div>
              </div>
              <div>
                <div className="font-mono text-xs text-[#757285]">Local Vectors</div>
                <div className="mt-1 font-display text-sm font-semibold text-[#111118]">
                  BGE-Small · 384d
                </div>
              </div>
              <div className="col-span-2 sm:col-span-1">
                <div className="font-mono text-xs text-[#757285]">Vector Store</div>
                <div className="mt-1 font-display text-sm font-semibold text-[#111118]">
                  Qdrant · Cosine Search
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6">
            <KnowledgeNetworkGraphic />
          </div>
        </div>

        <section
          aria-label="Active research pipeline capabilities"
          className="mt-16 sm:mt-20"
        >
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span className="font-mono text-xs font-semibold tracking-wider text-[#632BFF] uppercase">
                Implemented Foundation
              </span>
              <h2 className="mt-1 font-display text-2xl font-bold tracking-tight text-[#111118]">
                Built for Verifiable Academic Workflows
              </h2>
            </div>
            <Badge tone="neutral" className="font-mono">
              Phases 1–5 Live · Phases 6+ Roadmap
            </Badge>
          </div>

          <div className="mt-6 grid gap-5 md:grid-cols-3">
            {LIVE_ENGINES.map((item) => {
              const IconComp = item.icon;
              return (
                <div
                  key={item.step}
                  className="group rounded-2xl border border-[#E5DFD3] bg-white p-6 shadow-[var(--kw-shadow-sm)] transition duration-200 hover:-translate-y-0.5 hover:border-[#D2C9B8] hover:shadow-[var(--kw-shadow-md)]"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] text-[#111118] transition group-hover:border-[#632BFF]/30 group-hover:bg-[#EFE9FF] group-hover:text-[#632BFF]">
                      <IconComp className="h-5 w-5" />
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs text-[#757285]">
                        {item.step}
                      </span>
                      <Badge tone={item.tone}>{item.badge}</Badge>
                    </div>
                  </div>
                  <h3 className="mt-4 font-display text-base font-semibold text-[#111118]">
                    {item.title}
                  </h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#454354]">
                    {item.description}
                  </p>
                </div>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
