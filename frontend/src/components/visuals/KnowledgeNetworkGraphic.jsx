import { useState } from "react";

const NODES = [
  {
    id: "ingest",
    label: "01 · PDF Extraction",
    detail: "PyMuPDF isolates page-level text and metadata without inventing scanned content.",
    cx: 86,
    cy: 84,
    color: "#111118",
    accent: "#0EA5E9",
  },
  {
    id: "chunk",
    label: "02 · Token Chunking",
    detail: "Splits research prose into 800-token overlapping windows with page & section provenance.",
    cx: 86,
    cy: 216,
    color: "#111118",
    accent: "#B8F230",
  },
  {
    id: "embed",
    label: "03 · BGE Embeddings",
    detail: "Encodes chunks locally on CPU into normalized 384-dimensional semantic vectors.",
    cx: 230,
    cy: 150,
    color: "#632BFF",
    accent: "#B8F230",
  },
  {
    id: "synthesis",
    label: "04 · Qdrant Semantic Search",
    detail: "Persistent 384-d cosine vector database enabling document-filtered passage discovery.",
    cx: 364,
    cy: 150,
    color: "#111118",
    accent: "#FF5A3C",
  },
];

export default function KnowledgeNetworkGraphic() {
  const [activeId, setActiveId] = useState("embed");
  const activeNode = NODES.find((n) => n.id === activeId) || NODES[2];

  return (
    <div className="relative overflow-hidden rounded-3xl border border-[#E5DFD3] bg-white p-5 shadow-[var(--kw-shadow-lg)] sm:p-6">
      <div
        className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full opacity-40 blur-3xl"
        style={{
          background:
            "radial-gradient(circle, rgba(99,43,255,0.34) 0%, rgba(14,165,233,0.18) 55%, transparent 75%)",
        }}
        aria-hidden="true"
      />

      <div className="relative flex items-center justify-between gap-3 border-b border-[#E5DFD3] pb-3.5">
        <div className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-[#B8F230] ring-2 ring-[#142204]/15" />
          <span className="font-mono text-[11px] font-medium tracking-wide text-[#454354] uppercase">
            Knowledge Topology
          </span>
        </div>
        <span className="rounded-full border border-[#E5DFD3] bg-[#FAF8F4] px-2.5 py-0.5 font-mono text-[10px] text-[#757285]">
          Interactive Architecture Map
        </span>
      </div>

      <div className="relative mt-4 rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-3 kw-grid-pattern">
        <svg
          viewBox="0 0 440 290"
          className="h-auto w-full select-none"
          role="img"
          aria-label="Knowlith research intelligence pipeline topology"
        >
          <defs>
            <linearGradient id="kwCoreGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#632BFF" />
              <stop offset="100%" stopColor="#0EA5E9" />
            </linearGradient>
          </defs>

          {/* Background constellation orbits */}
          <circle
            cx="230"
            cy="150"
            r="96"
            fill="none"
            stroke="#E5DFD3"
            strokeWidth="1"
            strokeDasharray="3 5"
          />
          <circle
            cx="230"
            cy="150"
            r="56"
            fill="none"
            stroke="#632BFF"
            strokeOpacity="0.22"
            strokeWidth="1.2"
          />

          {/* Connecting vector threads */}
          <path
            d="M 106 84 C 155 84, 175 135, 206 146"
            fill="none"
            stroke={activeId === "ingest" || activeId === "embed" ? "#632BFF" : "#C9C1B2"}
            strokeWidth="2"
            className="kw-dash-flow"
          />
          <path
            d="M 106 216 C 155 216, 175 165, 206 154"
            fill="none"
            stroke={activeId === "chunk" || activeId === "embed" ? "#632BFF" : "#C9C1B2"}
            strokeWidth="2"
            className="kw-dash-flow"
          />
          <path
            d="M 86 106 L 86 194"
            fill="none"
            stroke="#0EA5E9"
            strokeOpacity="0.55"
            strokeWidth="1.5"
            strokeDasharray="4 4"
          />
          <path
            d="M 254 150 L 340 150"
            fill="none"
            stroke={activeId === "synthesis" || activeId === "embed" ? "#FF5A3C" : "#C9C1B2"}
            strokeWidth="2"
            className="kw-dash-flow"
          />

          {/* Decorative secondary citation anchors */}
          <circle cx="364" cy="76" r="6" fill="#E8F6FE" stroke="#0EA5E9" strokeWidth="1.5" />
          <circle cx="364" cy="224" r="6" fill="#EEF9CE" stroke="#89C409" strokeWidth="1.5" />
          <line x1="364" y1="84" x2="364" y2="124" stroke="#D2C9B8" strokeWidth="1.2" strokeDasharray="3 3" />
          <line x1="364" y1="176" x2="364" y2="216" stroke="#D2C9B8" strokeWidth="1.2" strokeDasharray="3 3" />

          <text x="364" y="61" textAnchor="middle" className="fill-[#757285] font-mono text-[9px]">
            CITATIONS
          </text>
          <text x="364" y="244" textAnchor="middle" className="fill-[#757285] font-mono text-[9px]">
            GAP SIGNALS
          </text>

          {/* Interactive pipeline nodes */}
          {NODES.map((node) => {
            const isActive = node.id === activeId;
            const radius = node.id === "embed" ? 26 : 21;
            return (
              <g
                key={node.id}
                onMouseEnter={() => setActiveId(node.id)}
                onClick={() => setActiveId(node.id)}
                className="cursor-pointer"
                role="button"
                tabIndex={0}
                aria-label={node.label}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setActiveId(node.id);
                  }
                }}
              >
                {isActive && (
                  <circle
                    cx={node.cx}
                    cy={node.cy}
                    r={radius + 9}
                    fill={node.accent}
                    fillOpacity="0.22"
                    className="kw-node-pulse"
                  />
                )}
                <circle
                  cx={node.cx}
                  cy={node.cy}
                  r={radius}
                  fill={node.id === "embed" ? "url(#kwCoreGrad)" : node.color}
                  stroke={isActive ? node.accent : "#FFFFFF"}
                  strokeWidth="2.5"
                />
                <circle cx={node.cx} cy={node.cy} r="5" fill={node.accent} />
                <text
                  x={node.cx}
                  y={node.cy + radius + 16}
                  textAnchor="middle"
                  className="fill-[#111118] font-mono text-[9.5px] font-semibold"
                >
                  {node.label.split("·")[1]?.trim()}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E5DFD3] bg-[#F3EFE7]/75 px-4 py-3">
        <div className="min-w-0 flex-1">
          <p className="font-mono text-[11px] font-semibold text-[#632BFF]">
            {activeNode.label}
          </p>
          <p className="mt-0.5 text-xs leading-relaxed text-[#454354]">
            {activeNode.detail}
          </p>
        </div>
        <div className="flex gap-1.5">
          {NODES.map((n) => (
            <button
              key={n.id}
              type="button"
              onClick={() => setActiveId(n.id)}
              aria-label={`Select ${n.label}`}
              className={`h-2 rounded-full transition-all ${
                n.id === activeId ? "w-6 bg-[#632BFF]" : "w-2 bg-[#D2C9B8] hover:bg-[#757285]"
              }`}
            />
          ))}
        </div>
      </div>
    </div>
  );
}
