import { useState } from "react";
import Badge from "../ui/Badge";
import Button from "../ui/Button";
import Dropdown from "../ui/Dropdown";
import {
  BookIcon,
  ChunksIcon,
  CloseIcon,
  CompareIcon,
  DashboardIcon,
  DocumentIcon,
  EmbeddingsIcon,
  GapIcon,
  KnowlithLogo,
  MenuIcon,
  PreviewIcon,
  RefreshIcon,
  SearchIcon,
  ShieldCheckIcon,
  SparklesIcon,
  UploadCloudIcon,
} from "../ui/Icons";

export const WORKSPACE_NAV_GROUPS = [
  {
    title: "Workspace",
    items: [
      { id: "dashboard", label: "Dashboard", icon: DashboardIcon },
      { id: "documents", label: "Documents", icon: DocumentIcon, showCount: true },
      { id: "preview", label: "Document Preview", icon: PreviewIcon },
      { id: "chunks", label: "Chunk Explorer", icon: ChunksIcon },
      { id: "embeddings", label: "Embeddings", icon: EmbeddingsIcon },
      { id: "search", label: "Semantic Search", icon: SearchIcon, showPoints: true },
    ],
  },
  {
    title: "Synthesis Suite",
    items: [
      { id: "assistant", label: "AI Research Assistant", icon: SparklesIcon, soon: true },
      { id: "compare", label: "Cross-Paper Compare", icon: CompareIcon, soon: true },
      { id: "literature", label: "Literature Review", icon: BookIcon, soon: true },
      { id: "gaps", label: "Research Gap Analysis", icon: GapIcon, soon: true },
      { id: "evaluation", label: "RAG Evaluation", icon: ShieldCheckIcon, soon: true },
    ],
  },
];

const VIEW_META = {
  dashboard: {
    title: "Research Dashboard",
    subtitle: "Session overview, document metrics, and pipeline readiness",
  },
  documents: {
    title: "Documents Workspace",
    subtitle: "Upload academic PDFs, track extraction status, and manage session papers",
  },
  preview: {
    title: "Document Preview",
    subtitle: "Inspect page-numbered text extractions and paper metadata",
  },
  chunks: {
    title: "Text Chunks Explorer",
    subtitle: "Explore token-aware chunks with source page and section provenance",
  },
  embeddings: {
    title: "Embedding Engine",
    subtitle: "Generate 384-dimensional local vectors with BAAI/bge-small-en-v1.5",
  },
  assistant: {
    title: "AI Research Assistant",
    subtitle: "Citation-grounded Q&A module (Upcoming Phase)",
  },
  search: {
    title: "Semantic Search",
    subtitle: "Cosine similarity retrieval across indexed Qdrant research passages",
  },
  compare: {
    title: "Cross-Paper Comparison",
    subtitle: "Side-by-side methodology and findings matrix (Upcoming Phase)",
  },
  literature: {
    title: "Literature Review Generator",
    subtitle: "Structured synthesis across uploaded papers (Upcoming Phase)",
  },
  gaps: {
    title: "Research Gap Analysis",
    subtitle: "Evidence-backed open problem identification (Upcoming Phase)",
  },
  evaluation: {
    title: "RAG Evaluation & Reports",
    subtitle: "Faithfulness metrics via Ragas and PDF exports (Upcoming Phase)",
  },
};

export default function WorkspaceShell({
  activeView,
  onNavigate,
  onBackToWelcome,
  documents,
  activeDocumentId,
  onSelectDocument,
  onOpenQuickUpload,
  healthState,
  onRecheckHealth,
  vectorStoreStatus,
  children,
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const currentMeta = VIEW_META[activeView] || VIEW_META.dashboard;

  const documentOptions = documents.map((item) => ({
    value: item.document.document_id,
    label: item.document.metadata?.title || item.document.filename,
    sublabel: `${item.document.total_pages} pages · ${item.document.filename}`,
  }));

  const handleNavClick = (viewId) => {
    onNavigate(viewId);
    setMobileMenuOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#FAF8F4] px-4 py-5">
      <div>
        <div className="flex items-center justify-between px-2">
          <button
            type="button"
            onClick={onBackToWelcome}
            className="flex items-center gap-2.5 text-left transition hover:opacity-85 focus-visible:outline-2 focus-visible:outline-[#632BFF]"
          >
            <KnowlithLogo className="h-8 w-8 shrink-0" />
            <div>
              <span className="font-display block text-base font-bold tracking-tight text-[#111118]">
                Knowlith
              </span>
              <span className="font-mono block text-[10px] text-[#757285]">
                Research Studio
              </span>
            </div>
          </button>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            className="rounded-lg p-1.5 text-[#757285] hover:bg-[#F3EFE7] lg:hidden"
            aria-label="Close navigation menu"
          >
            <CloseIcon className="h-4 w-4" />
          </button>
        </div>

        <nav aria-label="Workspace navigation" className="mt-7 space-y-6">
          {WORKSPACE_NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <div className="px-2.5 font-mono text-[10px] font-semibold tracking-wider text-[#757285] uppercase">
                {group.title}
              </div>
              <ul className="mt-2 space-y-1">
                {group.items.map((item) => {
                  const IconComp = item.icon;
                  const isActive = activeView === item.id;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onClick={() => handleNavClick(item.id)}
                        className={`group relative flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-[13px] font-medium transition duration-150 ${
                          isActive
                            ? "bg-[#111118] text-[#FAF8F4] shadow-xs"
                            : "text-[#454354] hover:bg-[#F3EFE7] hover:text-[#111118]"
                        }`}
                      >
                        <span className="flex min-w-0 items-center gap-2.5">
                          {isActive && (
                            <span
                              className="h-4 w-1 rounded-full bg-[#B8F230]"
                              aria-hidden="true"
                            />
                          )}
                          <IconComp
                            className={`h-4 w-4 shrink-0 ${
                              isActive
                                ? "text-[#B8F230]"
                                : "text-[#757285] group-hover:text-[#111185]"
                            }`}
                          />
                          <span className="truncate">{item.label}</span>
                        </span>

                        {item.showCount && documents.length > 0 && (
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                              isActive
                                ? "bg-[#632BFF] text-white"
                                : "bg-[#E5DFD3] text-[#111118]"
                            }`}
                          >
                            {documents.length}
                          </span>
                        )}

                        {item.showPoints && (vectorStoreStatus?.total_points ?? 0) > 0 && (
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                              isActive
                                ? "bg-[#632BFF] text-white"
                                : "bg-[#E8F6FE] text-[#0369A1]"
                            }`}
                          >
                            {vectorStoreStatus.total_points}
                          </span>
                        )}

                        {item.soon && (
                          <span
                            className={`rounded-full px-2 py-0.5 font-mono text-[10px] ${
                              isActive
                                ? "bg-white/15 text-[#FAF8F4]"
                                : "bg-[#F3EFE7] text-[#757285]"
                            }`}
                          >
                            Soon
                          </span>
                        )}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      <div className="mt-6 space-y-2.5 border-t border-[#E5DFD3] pt-4">
        <div className="rounded-xl border border-[#E5DFD3] bg-white p-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${
                  healthState.status === "connected"
                    ? "bg-[#8BD000]"
                    : healthState.status === "error"
                      ? "bg-[#FF5A3C]"
                      : "bg-[#0EA5E9] animate-pulse"
                }`}
              />
              <span className="font-mono text-[11px] font-medium text-[#111118]">
                {healthState.status === "connected"
                  ? "FastAPI Connected"
                  : healthState.status === "error"
                    ? "API Unreachable"
                    : "Connecting..."}
              </span>
            </div>
            <button
              type="button"
              onClick={onRecheckHealth}
              aria-label="Re-check API health"
              className="rounded-md p-1 text-[#757285] transition hover:bg-[#F3EFE7] hover:text-[#111118]"
            >
              <RefreshIcon className="h-3.5 w-3.5" />
            </button>
          </div>
          <p className="mt-1 font-mono text-[10px] text-[#757285]">
            {healthState.data
              ? `${healthState.data.service} v${healthState.data.version} · ${healthState.data.environment}`
              : "Port 8000 · Local Inference"}
          </p>
          <p className="mt-0.5 font-mono text-[10px] text-[#454354]">
            {vectorStoreStatus?.connected
              ? `Qdrant ${vectorStoreStatus.mode} · ${vectorStoreStatus.total_points} pts`
              : "Qdrant status unavailable"}
          </p>
        </div>

        <button
          type="button"
          onClick={onBackToWelcome}
          className="w-full rounded-xl px-3 py-1.5 text-left text-xs font-medium text-[#757285] transition hover:bg-[#F3EFE7] hover:text-[#111118]"
        >
          ← Return to Welcome
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#FAF8F4] text-[#111118]">
      {/* Desktop fixed sidebar */}
      <aside className="hidden w-[264px] shrink-0 border-r border-[#E5DFD3] lg:sticky lg:top-0 lg:block lg:h-screen lg:overflow-y-auto">
        {sidebarContent}
      </aside>

      {/* Mobile slide-over drawer */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile workspace navigation"
        >
          <div
            className="fixed inset-0 bg-[#111118]/45 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative z-10 h-full w-72 border-r border-[#E5DFD3] bg-[#FAF8F4] shadow-xl">
            {sidebarContent}
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-[#E5DFD3] bg-[#FAF8F4]/92 backdrop-blur">
          <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                className="rounded-xl border border-[#E5DFD3] bg-white p-2 text-[#111118] lg:hidden"
                aria-label="Open navigation menu"
              >
                <MenuIcon className="h-4 w-4" />
              </button>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <h1 className="truncate font-display text-base font-bold tracking-tight text-[#111118] sm:text-xl">
                    {currentMeta.title}
                  </h1>
                  <Badge
                    tone="neutral"
                    className="hidden whitespace-nowrap font-mono md:inline-flex"
                  >
                    Session Memory
                  </Badge>
                </div>
                <p className="hidden truncate text-xs text-[#454354] sm:block">
                  {currentMeta.subtitle}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              {documents.length > 0 && (
                <Dropdown
                  value={activeDocumentId}
                  options={documentOptions}
                  onChange={onSelectDocument}
                  placeholder="Active Paper"
                  label="Select active paper"
                  className="hidden w-52 sm:block"
                />
              )}
              <Button variant="primary" size="sm" onClick={onOpenQuickUpload}>
                <UploadCloudIcon className="h-3.5 w-3.5" />
                <span>Upload PDF</span>
              </Button>
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-7 sm:px-8 sm:py-9">
          <div key={activeView} className="kw-page-enter">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
