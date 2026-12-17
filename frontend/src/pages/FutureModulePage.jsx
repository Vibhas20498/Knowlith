import Badge from "../components/ui/Badge";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import {
  ArrowRightIcon,
  BookIcon,
  CompareIcon,
  GapIcon,
  SearchIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from "../components/ui/Icons";

const MODULE_SPECS = {
  assistant: {
    icon: SparklesIcon,
    phase: "Planned · Phase 6 (Gemini + RAG)",
    title: "AI Research Assistant",
    summary:
      "Ask deep analytical questions across uploaded academic papers with inline source citations and exact page-number references.",
    capabilities: [
      "Grounded question answering anchored strictly to retrieved document chunks",
      "Click-through page citations linked back to Document Preview",
      "Honest abstention when retrieved passages lack supporting evidence",
    ],
    stack: ["Google Gemini API", "LangChain", "Qdrant"],
  },
  search: {
    icon: SearchIcon,
    phase: "Planned · Phase 5 (Qdrant Vector Store)",
    title: "Semantic Search",
    summary:
      "Query across all indexed 384-dimensional chunk vectors using cosine similarity and metadata filtering by paper or section.",
    capabilities: [
      "Persistent vector indexing of normalized BAAI/bge-small-en-v1.5 embeddings",
      "Section-scoped and multi-paper filtered similarity search",
      "Ranked passage results with similarity scores and page citations",
    ],
    stack: ["Qdrant", "BAAI/bge-small-en-v1.5"],
  },
  compare: {
    icon: CompareIcon,
    phase: "Planned · Phase 7",
    title: "Cross-Paper Comparison",
    summary:
      "Compare datasets, methodologies, baselines, and conclusions across multiple research papers in a structured comparison matrix.",
    capabilities: [
      "Side-by-side extraction of research methods and evaluation metrics",
      "Agreement vs. contradiction synthesis backed by retrieved chunks",
      "Exportable structured comparison summaries",
    ],
    stack: ["Qdrant", "Google Gemini API"],
  },
  literature: {
    icon: BookIcon,
    phase: "Planned · Phase 7",
    title: "Literature Review Generator",
    summary:
      "Synthesize cohesive thematic literature reviews organized around research threads across your uploaded bibliography.",
    capabilities: [
      "Thematic clustering across selected papers",
      "Inline author, title, and page-level citation tracking",
      "Downloadable structured PDF reports via ReportLab",
    ],
    stack: ["Google Gemini API", "ReportLab"],
  },
  gaps: {
    icon: GapIcon,
    phase: "Planned · Phase 8",
    title: "Research Gap Analysis",
    summary:
      "Surface under-explored methodologies, dataset limitations, and open questions backed by explicit evidence from retrieved Limitations and Discussion sections.",
    capabilities: [
      "Extracts stated limitations across multiple papers",
      "Identifies unaddressed cross-paper methodological combinations",
      "Links every identified gap to verbatim supporting evidence",
    ],
    stack: ["Qdrant", "Google Gemini API"],
  },
  evaluation: {
    icon: ShieldCheckIcon,
    phase: "Planned · Phase 9 (Ragas + ReportLab)",
    title: "RAG Evaluation & PDF Reports",
    summary:
      "Measure retrieval precision, faithfulness, and answer relevance quantitatively using Ragas and export audit-ready PDF reports.",
    capabilities: [
      "Automated Ragas faithfulness and context-recall scoring",
      "Traceable evaluation runs per document set",
      "Downloadable research & evaluation reports via ReportLab",
    ],
    stack: ["Ragas", "ReportLab", "PostgreSQL"],
  },
};

export default function FutureModulePage({
  moduleId,
  documents,
  onNavigate,
  onOpenQuickUpload,
}) {
  const spec = MODULE_SPECS[moduleId] || MODULE_SPECS.assistant;
  const IconComp = spec.icon;
  const embeddedCount = documents.filter(
    (d) => d.embeddings?.processing_status === "completed"
  ).length;

  return (
    <div className="space-y-6">
      <Card className="relative overflow-hidden p-7 sm:p-8">
        <div
          className="pointer-events-none absolute -top-24 -right-16 h-56 w-56 rounded-full opacity-50 blur-3xl"
          style={{
            background:
              "radial-gradient(circle, rgba(14,165,233,0.22) 0%, rgba(99,43,255,0.16) 60%, transparent 80%)",
          }}
          aria-hidden="true"
        />

        <div className="relative max-w-3xl">
          <div className="flex flex-wrap items-center gap-2.5">
            <Badge tone="sky" className="font-mono">
              {spec.phase}
            </Badge>
            <Badge tone="neutral">Coming Soon</Badge>
          </div>

          <div className="mt-4 flex items-center gap-3.5">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-[#111118] text-[#B8F230]">
              <IconComp className="h-6 w-6" />
            </div>
            <h2 className="font-display text-2xl font-bold tracking-tight text-[#111118] sm:text-3xl">
              {spec.title}
            </h2>
          </div>

          <p className="mt-4 text-sm leading-relaxed text-[#454354] sm:text-base">
            {spec.summary}
          </p>

          <div className="mt-6 flex flex-wrap gap-2">
            {spec.stack.map((tech) => (
              <Badge key={tech} tone="violet" className="font-mono">
                {tech}
              </Badge>
            ))}
          </div>
        </div>
      </Card>

      <div className="grid gap-6 md:grid-cols-2">
        <Card className="p-6">
          <h3 className="font-display text-base font-semibold text-[#111118]">
            Planned Capabilities
          </h3>
          <ul className="mt-4 space-y-3">
            {spec.capabilities.map((cap) => (
              <li key={cap} className="flex items-start gap-2.5 text-sm text-[#454354]">
                <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[#632BFF]" />
                <span>{cap}</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card className="p-6">
          <h3 className="font-display text-base font-semibold text-[#111118]">
            Current Foundation Readiness
          </h3>
          <p className="mt-2 text-xs leading-relaxed text-[#454354]">
            This module is intentionally unimplemented while Phases 1–4 focus on clean
            ingestion, chunking, and embeddings. Your current session progress:
          </p>

          <div className="mt-4 grid grid-cols-2 gap-3">
            <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
              <div className="font-mono text-[11px] text-[#757285]">
                Papers Uploaded
              </div>
              <div className="mt-0.5 font-display text-xl font-bold text-[#111118]">
                {documents.length}
              </div>
            </div>
            <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] px-3.5 py-2.5">
              <div className="font-mono text-[11px] text-[#757285]">
                Papers Embedded
              </div>
              <div className="mt-0.5 font-display text-xl font-bold text-[#111118]">
                {embeddedCount}
              </div>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap gap-2.5">
            <Button variant="primary" size="sm" onClick={() => onNavigate("documents")}>
              Open Documents
              <ArrowRightIcon className="h-3.5 w-3.5" />
            </Button>
            <Button variant="secondary" size="sm" onClick={onOpenQuickUpload}>
              Upload New PDF
            </Button>
          </div>
        </Card>
      </div>
    </div>
  );
}
