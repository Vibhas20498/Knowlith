import { useCallback, useEffect, useState } from "react";
import { API_BASE_URL, fetchHealthStatus } from "../services/api";

const PLANNED_CAPABILITIES = [
  {
    title: "Multi-Paper Ingestion",
    description: "Upload, organize, and extract structured text from academic PDFs.",
  },
  {
    title: "Citation-Grounded RAG",
    description: "Ask research questions backed by semantic retrieval and page references.",
  },
  {
    title: "Cross-Paper Synthesis",
    description: "Compare methodologies, surface research gaps, and export PDF reports.",
  },
];

export default function LandingPage() {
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
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800/80 bg-slate-950/80 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-400/30 text-indigo-300 font-semibold">
              K
            </div>
            <span className="text-lg font-semibold tracking-tight text-white">
              Knowlith
            </span>
          </div>
          <span className="rounded-full border border-slate-800 bg-slate-900 px-3 py-1 text-xs font-medium text-slate-400">
            Foundation Stage
          </span>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col justify-center px-6 py-16">
        <div className="max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
            AI-Powered Research Intelligence &amp; Knowledge Synthesis Platform
          </p>
          <h1 className="mt-3 text-4xl font-bold tracking-tight text-white sm:text-5xl">
            Knowlith
          </h1>
          <p className="mt-4 text-xl text-slate-300">
            Understand Research. Connect Ideas. Discover Knowledge.
          </p>
        </div>

        <section
          aria-label="Backend connectivity status"
          className="mt-10 rounded-xl border border-slate-800 bg-slate-900/70 p-6"
        >
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  status === "connected"
                    ? "bg-emerald-400"
                    : status === "error"
                      ? "bg-rose-400"
                      : "bg-amber-400 animate-pulse"
                }`}
              />
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Backend API Connection
                </h2>
                <p className="text-xs text-slate-400">
                  Endpoint: <code className="text-slate-300">{API_BASE_URL}/health</code>
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => checkBackend()}
              disabled={status === "checking"}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
            >
              {status === "checking" ? "Checking..." : "Re-check"}
            </button>
          </div>

          <div className="mt-4 border-t border-slate-800 pt-4 text-sm">
            {status === "checking" && (
              <p className="text-slate-400">Connecting to FastAPI backend...</p>
            )}

            {status === "connected" && health && (
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="rounded-lg bg-slate-950/70 px-3.5 py-2.5 border border-slate-800/80">
                  <div className="text-xs text-slate-400">Status</div>
                  <div className="mt-0.5 font-medium text-emerald-400">
                    {health.status}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/70 px-3.5 py-2.5 border border-slate-800/80">
                  <div className="text-xs text-slate-400">Service</div>
                  <div className="mt-0.5 font-medium text-slate-200">
                    {health.service} v{health.version}
                  </div>
                </div>
                <div className="rounded-lg bg-slate-950/70 px-3.5 py-2.5 border border-slate-800/80">
                  <div className="text-xs text-slate-400">Environment</div>
                  <div className="mt-0.5 font-medium text-slate-200">
                    {health.environment}
                  </div>
                </div>
              </div>
            )}

            {status === "error" && (
              <p className="text-rose-300">
                Could not connect to backend ({errorMessage}). Ensure the FastAPI
                server is running.
              </p>
            )}
          </div>
        </section>

        <section
          aria-label="Planned platform capabilities"
          className="mt-8 grid gap-4 sm:grid-cols-3"
        >
          {PLANNED_CAPABILITIES.map((item) => (
            <div
              key={item.title}
              className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-5"
            >
              <h3 className="text-sm font-semibold text-white">{item.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                {item.description}
              </p>
            </div>
          ))}
        </section>
      </main>
    </div>
  );
}
