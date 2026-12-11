import { useCallback, useEffect, useState } from "react";
import { API_BASE_URL, fetchHealthStatus } from "../services/api";

const PLATFORM_CAPABILITIES = [
  {
    title: "PDF Ingestion & Extraction",
    status: "Active",
    description:
      "Upload academic PDFs and extract structured metadata and page-numbered text.",
  },
  {
    title: "Citation-Grounded RAG",
    status: "Planned",
    description:
      "Ask research questions backed by semantic retrieval and page references.",
  },
  {
    title: "Cross-Paper Synthesis",
    status: "Planned",
    description:
      "Compare methodologies, identify research gaps, and export PDF reports.",
  },
];

export default function LandingPage({ onOpenDocuments }) {
  const [health, setHealth] = useState(null);
  const [status, setStatus] = useState("checking"); // "checking" | "connected" | "error"
  const [errorMessage, setErrorMessage] = useState("");

  const checkBackend = useCallback(async (signal) => {
    setStatus("checking");
    setErrorMessage("");

    try {
      const data = await fetchHealthStatus(signal);
      setHealth(data);
      setStatus("connected");
    } catch (err) {
      if (err.name === "AbortError") {
        return;
      }
      setHealth(null);
      setStatus("error");
      setErrorMessage(err.message || "Unable to reach backend API.");
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    checkBackend(controller.signal);
    return () => controller.abort();
  }, [checkBackend]);

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-4 py-12 sm:px-6">
      <div className="max-w-3xl">
        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-600">
          AI-Powered Research Intelligence &amp; Knowledge Synthesis Platform
        </p>
        <h1 className="mt-3 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
          Knowlith
        </h1>
        <p className="mt-4 text-lg text-slate-600 sm:text-xl">
          Understand Research. Connect Ideas. Discover Knowledge.
        </p>

        {onOpenDocuments && (
          <div className="mt-7">
            <button
              type="button"
              onClick={onOpenDocuments}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-indigo-700"
            >
              Upload &amp; Extract PDF
              <span aria-hidden="true">&rarr;</span>
            </button>
          </div>
        )}
      </div>

      <section
        aria-label="Backend connectivity status"
        className="mt-10 rounded-xl border border-slate-200 bg-white p-6 shadow-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                status === "connected"
                  ? "bg-emerald-500"
                  : status === "error"
                    ? "bg-rose-500"
                    : "bg-amber-500 animate-pulse"
              }`}
            />
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Backend API Connection
              </h2>
              <p className="text-xs text-slate-500">
                Endpoint:{" "}
                <code className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">
                  {API_BASE_URL}/health
                </code>
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => checkBackend()}
            disabled={status === "checking"}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50"
          >
            {status === "checking" ? "Checking..." : "Re-check"}
          </button>
        </div>

        <div className="mt-4 border-t border-slate-100 pt-4 text-sm">
          {status === "checking" && (
            <p className="text-slate-500">Connecting to FastAPI backend...</p>
          )}

          {status === "connected" && health && (
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
                <div className="text-xs text-slate-500">Status</div>
                <div className="mt-0.5 font-semibold text-emerald-700">
                  {health.status}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
                <div className="text-xs text-slate-500">Service</div>
                <div className="mt-0.5 font-semibold text-slate-900">
                  {health.service} v{health.version}
                </div>
              </div>
              <div className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5">
                <div className="text-xs text-slate-500">Environment</div>
                <div className="mt-0.5 font-semibold text-slate-900">
                  {health.environment}
                </div>
              </div>
            </div>
          )}

          {status === "error" && (
            <p className="text-rose-700">
              Could not connect to backend ({errorMessage}). Ensure the FastAPI
              server is running.
            </p>
          )}
        </div>
      </section>

      <section
        aria-label="Platform capabilities"
        className="mt-8 grid gap-4 sm:grid-cols-3"
      >
        {PLATFORM_CAPABILITIES.map((item) => (
          <div
            key={item.title}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">{item.title}</h3>
              <span
                className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                  item.status === "Active"
                    ? "bg-indigo-50 text-indigo-700"
                    : "bg-slate-100 text-slate-600"
                }`}
              >
                {item.status}
              </span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {item.description}
            </p>
          </div>
        ))}
      </section>
    </main>
  );
}
