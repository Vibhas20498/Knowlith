import { useState } from "react";
import Badge from "../ui/Badge";

const SAMPLE_CLUSTERS = [
  {
    id: "methods",
    label: "Methodology Cluster",
    color: "#632BFF",
    bg: "#EFE9FF",
    points: [
      { x: 96, y: 74, tag: "Chunk #03 · p.3", dx: -10, dy: -11 },
      { x: 122, y: 98, tag: "Chunk #04 · p.4", dx: -44, dy: -11 },
      { x: 82, y: 112, tag: "Chunk #05 · p.4", dx: -16, dy: 16 },
    ],
  },
  {
    id: "results",
    label: "Evaluation & Results",
    color: "#0EA5E9",
    bg: "#E8F6FE",
    points: [
      { x: 274, y: 74, tag: "Chunk #07 · p.6", dx: 10, dy: 3 },
      { x: 298, y: 98, tag: "Chunk #08 · p.7", dx: 10, dy: 3 },
      { x: 262, y: 118, tag: "Chunk #09 · p.7", dx: 10, dy: 4 },
    ],
  },
  {
    id: "gaps",
    label: "Limitations & Future Work",
    color: "#FF5A3C",
    bg: "#FFF0EC",
    points: [
      { x: 210, y: 196, tag: "Chunk #11 · p.9", dx: 10, dy: 3 },
      { x: 238, y: 214, tag: "Chunk #12 · p.10", dx: 10, dy: 3 },
    ],
  },
];

export default function VectorSpaceDiagram() {
  const [activeClusterId, setActiveClusterId] = useState("methods");
  const activeCluster =
    SAMPLE_CLUSTERS.find((c) => c.id === activeClusterId) || SAMPLE_CLUSTERS[0];

  return (
    <div className="rounded-2xl border border-[#E5DFD3] bg-white p-5 shadow-[var(--kw-shadow-sm)]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5DFD3] pb-3">
        <div>
          <h4 className="font-display text-sm font-semibold text-[#111118]">
            Semantic Vector Space Concept
          </h4>
          <p className="text-[11px] text-[#757285]">
            Hover or select a cluster to see how unit-normalized vectors group related
            sections by direction.
          </p>
        </div>
        <Badge tone="neutral" className="font-mono text-[10px]">
          Illustrative Diagram · Not Live Model Projections
        </Badge>
      </div>

      <div className="mt-4 grid items-center gap-4 lg:grid-cols-12">
        <div className="rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] p-2.5 lg:col-span-8 kw-grid-pattern">
          <svg
            viewBox="0 0 380 250"
            className="h-auto w-full"
            role="img"
            aria-label="Illustrative diagram of unit-normalized vector clusters"
          >
            {/* Origin & Unit Hypersphere projection */}
            <circle
              cx="190"
              cy="128"
              r="98"
              fill="none"
              stroke="#D2C9B8"
              strokeDasharray="4 4"
              strokeWidth="1.2"
            />
            <line x1="190" y1="20" x2="190" y2="236" stroke="#E5DFD3" strokeWidth="1" />
            <line x1="40" y1="128" x2="340" y2="128" stroke="#E5DFD3" strokeWidth="1" />
            <circle cx="190" cy="128" r="3.5" fill="#111118" />
            <text x="197" y="122" className="fill-[#757285] font-mono text-[9px]">
              origin
            </text>

            {SAMPLE_CLUSTERS.map((cluster) => {
              const isSelected = cluster.id === activeClusterId;
              return (
                <g
                  key={cluster.id}
                  onMouseEnter={() => setActiveClusterId(cluster.id)}
                  onClick={() => setActiveClusterId(cluster.id)}
                  className="cursor-pointer"
                >
                  {cluster.points.map((pt) => (
                    <g key={pt.tag}>
                      <line
                        x1="190"
                        y1="128"
                        x2={pt.x}
                        y2={pt.y}
                        stroke={cluster.color}
                        strokeOpacity={isSelected ? 0.55 : 0.16}
                        strokeWidth={isSelected ? 1.6 : 1}
                      />
                      <circle
                        cx={pt.x}
                        cy={pt.y}
                        r={isSelected ? 7.5 : 5}
                        fill={cluster.color}
                        fillOpacity={isSelected ? 1 : 0.45}
                        stroke="#FFFFFF"
                        strokeWidth="1.5"
                      />
                      {isSelected && (
                        <text
                          x={pt.x + (pt.dx ?? 10)}
                          y={pt.y + (pt.dy ?? 3)}
                          className="fill-[#111118] font-mono text-[8.5px] font-medium"
                        >
                          {pt.tag}
                        </text>
                      )}
                    </g>
                  ))}
                </g>
              );
            })}
          </svg>
        </div>

        <div className="space-y-2.5 lg:col-span-4">
          {SAMPLE_CLUSTERS.map((cluster) => {
            const isSelected = cluster.id === activeClusterId;
            return (
              <button
                key={cluster.id}
                type="button"
                onClick={() => setActiveClusterId(cluster.id)}
                className={`w-full rounded-xl border px-3.5 py-2.5 text-left transition ${
                  isSelected
                    ? "border-[#111118] bg-[#FAF8F4]"
                    : "border-[#E5DFD3] bg-white hover:bg-[#FAF8F4]"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: cluster.color }}
                  />
                  <span className="font-display text-xs font-semibold text-[#111118]">
                    {cluster.label}
                  </span>
                </div>
                <p className="mt-1 font-mono text-[10px] text-[#757285]">
                  {cluster.points.length} illustrative chunks · cosine-aligned
                </p>
              </button>
            );
          })}
          <p className="pt-1 text-[11px] leading-relaxed text-[#757285]">
            Active highlight: <strong className="text-[#111118]">{activeCluster.label}</strong>.
            Actual 384-d vectors are stored temporarily on the backend for Phase 5
            Qdrant indexing.
          </p>
        </div>
      </div>
    </div>
  );
}
