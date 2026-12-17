import { useCallback, useEffect, useRef, useState } from "react";
import PdfDropzone from "./components/PdfDropzone";
import WorkspaceShell from "./components/layout/WorkspaceShell";
import Button from "./components/ui/Button";
import Modal from "./components/ui/Modal";
import ToastContainer from "./components/ui/ToastContainer";
import ChunksPage from "./pages/ChunksPage";
import DashboardPage from "./pages/DashboardPage";
import DocumentsPage from "./pages/DocumentsPage";
import EmbeddingsPage from "./pages/EmbeddingsPage";
import FutureModulePage from "./pages/FutureModulePage";
import PreviewPage from "./pages/PreviewPage";
import SemanticSearchPage from "./pages/SemanticSearchPage";
import WelcomePage from "./pages/WelcomePage";
import {
  chunkDocument,
  deleteDocumentVectors,
  embedDocument,
  fetchHealthStatus,
  fetchRetrievalStatus,
  fetchVectorStoreStatus,
  indexDocumentVectors,
  reconcileRetrievalIndexes,
  uploadDocumentPdf,
} from "./services/api";

const MAX_CLIENT_BYTES = 20 * 1024 * 1024;
const FUTURE_MODULE_IDS = new Set([
  "assistant",
  "compare",
  "literature",
  "gaps",
  "evaluation",
]);

export default function App() {
  const [surface, setSurface] = useState("welcome"); // "welcome" | "workspace"
  const [activeView, setActiveView] = useState("dashboard");

  // Session state built strictly from real backend responses
  const [documents, setDocuments] = useState([]);
  const [activeDocumentId, setActiveDocumentId] = useState(null);
  const [activities, setActivities] = useState([]);

  // Backend & Qdrant status
  const [healthState, setHealthState] = useState({
    status: "checking",
    data: null,
    error: "",
  });
  const [vectorStoreStatus, setVectorStoreStatus] = useState(null);
  const [retrievalStatus, setRetrievalStatus] = useState(null);
  const [isReconcilingIndexes, setIsReconcilingIndexes] = useState(false);

  // Upload state
  const [selectedFile, setSelectedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [stageLabel, setStageLabel] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [uploadSuccess, setUploadSuccess] = useState("");
  const [quickUploadOpen, setQuickUploadOpen] = useState(false);

  // Chunking, embedding & indexing async states
  const [isChunking, setIsChunking] = useState(false);
  const [chunkError, setChunkError] = useState("");
  const [isEmbedding, setIsEmbedding] = useState(false);
  const [embeddingError, setEmbeddingError] = useState("");
  const [isIndexing, setIsIndexing] = useState(false);
  const [indexingError, setIndexingError] = useState("");
  const [isDeletingVectors, setIsDeletingVectors] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null); // { documentId, title } | null

  // Toast notifications
  const [toasts, setToasts] = useState([]);
  const toastCounter = useRef(0);

  const pushToast = useCallback((message, tone = "info") => {
    toastCounter.current += 1;
    const id = toastCounter.current;
    setToasts((prev) => [...prev, { id, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const recordActivity = useCallback((message, tone = "sky") => {
    setActivities((prev) => [
      {
        id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
        message,
        tone,
        timestamp: new Date(),
      },
      ...prev,
    ]);
  }, []);

  const refreshVectorStatus = useCallback(async (signal) => {
    const [qdrantOutcome, retrievalOutcome] = await Promise.allSettled([
      fetchVectorStoreStatus(signal),
      fetchRetrievalStatus(signal),
    ]);

    if (qdrantOutcome.status === "fulfilled") {
      setVectorStoreStatus(qdrantOutcome.value);
    } else if (qdrantOutcome.reason?.name !== "AbortError") {
      setVectorStoreStatus({
        connected: false,
        mode: "local",
        collection_name: "knowlith_research",
        collection_exists: false,
        vector_dimension: 384,
        distance_metric: "COSINE",
        total_points: 0,
        message:
          qdrantOutcome.reason?.message ||
          "Unable to reach Qdrant status endpoint.",
      });
    }

    if (retrievalOutcome.status === "fulfilled") {
      setRetrievalStatus(retrievalOutcome.value);
    } else if (retrievalOutcome.reason?.name !== "AbortError") {
      setRetrievalStatus(null);
    }
  }, []);

  const checkBackend = useCallback(
    async (signal) => {
      setHealthState((prev) => ({ ...prev, status: "checking", error: "" }));
      try {
        const data = await fetchHealthStatus(signal);
        setHealthState({ status: "connected", data, error: "" });
        refreshVectorStatus(signal);
      } catch (err) {
        if (err.name === "AbortError") return;
        setHealthState({
          status: "error",
          data: null,
          error: err.message || "Unable to reach backend API.",
        });
      }
    },
    [refreshVectorStatus]
  );

  useEffect(() => {
    const controller = new AbortController();
    checkBackend(controller.signal);
    return () => controller.abort();
  }, [checkBackend]);

  const activeEntry =
    documents.find((item) => item.document.document_id === activeDocumentId) ||
    documents[documents.length - 1] ||
    null;

  const handleSelectFile = (file) => {
    setUploadError("");
    setUploadSuccess("");
    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setSelectedFile(null);
      setUploadError("Unsupported file type. Please select a PDF (.pdf) document.");
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setUploadError("The selected file is empty (0 bytes).");
      return;
    }

    if (file.size > MAX_CLIENT_BYTES) {
      setSelectedFile(null);
      setUploadError("File exceeds the 20 MB maximum size limit.");
      return;
    }

    setSelectedFile(file);
  };

  const handleClearFile = () => {
    setSelectedFile(null);
    setUploadError("");
    setUploadSuccess("");
    setUploadProgress(0);
    setStageLabel("");
  };

  const handleUpload = async () => {
    if (!selectedFile || isUploading) return;

    setIsUploading(true);
    setUploadProgress(0);
    setStageLabel("Uploading PDF...");
    setUploadError("");
    setUploadSuccess("");

    const request = uploadDocumentPdf(selectedFile, {
      onProgress: (percent) => {
        setUploadProgress(percent);
        setStageLabel(
          percent >= 100
            ? "Extracting text page by page with PyMuPDF..."
            : "Uploading PDF..."
        );
      },
    });

    try {
      const result = await request.promise;
      setDocuments((prev) => [
        ...prev,
        {
          document: result,
          chunking: null,
          embeddings: null,
          indexing: null,
          uploadedAt: new Date(),
        },
      ]);
      setActiveDocumentId(result.document_id);
      setSelectedFile(null);
      setUploadSuccess(result.message || "PDF text extraction completed.");
      recordActivity(
        `Extracted ${result.total_pages} page(s) from "${result.metadata?.title || result.filename}"`,
        result.extraction_status === "completed" ? "lime" : "coral"
      );
      pushToast(`Extracted "${result.filename}" (${result.total_pages} pages)`, "success");

      if (quickUploadOpen) {
        setQuickUploadOpen(false);
        setSurface("workspace");
        setActiveView("preview");
      }
    } catch (err) {
      const msg = err.message || "Failed to process the uploaded PDF.";
      setUploadError(msg);
      pushToast(msg, "error");
    } finally {
      setIsUploading(false);
    }
  };

  const handleGenerateChunks = async (documentId) => {
    if (!documentId || isChunking) return false;
    setIsChunking(true);
    setChunkError("");
    setEmbeddingError("");
    setIndexingError("");

    try {
      const result = await chunkDocument(documentId);
      setDocuments((prev) =>
        prev.map((entry) =>
          entry.document.document_id === documentId
            ? { ...entry, chunking: result, embeddings: null, indexing: null }
            : entry
        )
      );
      recordActivity(
        `Generated ${result.total_chunks} chunk(s) for "${result.filename}"`,
        "sky"
      );
      pushToast(
        result.message || `Generated ${result.total_chunks} chunks`,
        "success"
      );
      return true;
    } catch (err) {
      const msg = err.message || "Failed to generate text chunks.";
      setChunkError(msg);
      pushToast(msg, "error");
      return false;
    } finally {
      setIsChunking(false);
    }
  };

  const handleGenerateEmbeddings = async (documentId) => {
    if (!documentId || isEmbedding) return false;
    setIsEmbedding(true);
    setEmbeddingError("");
    setIndexingError("");

    try {
      const result = await embedDocument(documentId);
      setDocuments((prev) =>
        prev.map((entry) =>
          entry.document.document_id === documentId
            ? { ...entry, embeddings: result, indexing: null }
            : entry
        )
      );
      recordActivity(
        `Computed ${result.total_chunks_processed} × ${result.embedding_dimension}d embeddings for "${result.filename}"`,
        "violet"
      );
      pushToast(
        result.message || `Generated embeddings for ${result.total_chunks_processed} chunks`,
        "success"
      );
      return true;
    } catch (err) {
      const msg = err.message || "Failed to generate embeddings.";
      setEmbeddingError(msg);
      pushToast(msg, "error");
      return false;
    } finally {
      setIsEmbedding(false);
    }
  };

  const handleIndexVectors = async (documentId) => {
    if (!documentId || isIndexing) return false;
    setIsIndexing(true);
    setIndexingError("");

    try {
      const result = await indexDocumentVectors(documentId);
      setDocuments((prev) =>
        prev.map((entry) =>
          entry.document.document_id === documentId
            ? { ...entry, indexing: result }
            : entry
        )
      );
      await refreshVectorStatus();
      recordActivity(
        `Indexed ${result.indexed_chunks} vector(s) into Qdrant collection "${result.collection_name}"`,
        "lime"
      );
      pushToast(
        result.message || `Indexed ${result.indexed_chunks} vectors into Qdrant`,
        "success"
      );
      return true;
    } catch (err) {
      const msg = err.message || "Failed to index vectors into Qdrant.";
      setIndexingError(msg);
      pushToast(msg, "error");
      return false;
    } finally {
      setIsIndexing(false);
    }
  };

  const handleConfirmDeleteVectors = async () => {
    if (!deleteTarget || isDeletingVectors) return;
    const { documentId, title } = deleteTarget;
    setIsDeletingVectors(true);

    try {
      const result = await deleteDocumentVectors(documentId);
      setDocuments((prev) =>
        prev.map((entry) =>
          entry.document.document_id === documentId
            ? { ...entry, indexing: null }
            : entry
        )
      );
      await refreshVectorStatus();
      recordActivity(
        `Deleted ${result.deleted_count} Qdrant vector(s) for "${title}"`,
        "coral"
      );
      pushToast(result.message, "success");
      setDeleteTarget(null);
    } catch (err) {
      const msg = err.message || "Failed to delete vectors from Qdrant.";
      pushToast(msg, "error");
    } finally {
      setIsDeletingVectors(false);
    }
  };

  const handleReconcileIndexes = async () => {
    if (isReconcilingIndexes) return;
    setIsReconcilingIndexes(true);
    try {
      const result = await reconcileRetrievalIndexes();
      await refreshVectorStatus();
      recordActivity(
        `Reconciled Qdrant & BM25 indexes (${result.lexical_chunks_after} lexical chunks)`,
        "sky"
      );
      pushToast(result.message, result.in_sync ? "success" : "info");
    } catch (err) {
      pushToast(err.message || "Failed to reconcile indexes.", "error");
    } finally {
      setIsReconcilingIndexes(false);
    }
  };

  const handleSelectDocument = (docId) => {
    setActiveDocumentId(docId);
    setChunkError("");
    setEmbeddingError("");
    setIndexingError("");
  };

  return (
    <>
      {surface === "welcome" ? (
        <WelcomePage
          healthState={healthState}
          onRecheckHealth={() => checkBackend()}
          onEnterWorkspace={() => {
            setSurface("workspace");
            setActiveView("dashboard");
          }}
          onStartUpload={() => {
            setSurface("workspace");
            setActiveView("documents");
          }}
        />
      ) : (
        <WorkspaceShell
          activeView={activeView}
          onNavigate={setActiveView}
          onBackToWelcome={() => setSurface("welcome")}
          documents={documents}
          activeDocumentId={activeEntry?.document.document_id || null}
          onSelectDocument={handleSelectDocument}
          onOpenQuickUpload={() => {
            setUploadError("");
            setQuickUploadOpen(true);
          }}
          healthState={healthState}
          onRecheckHealth={() => checkBackend()}
          vectorStoreStatus={vectorStoreStatus}
        >
          {activeView === "dashboard" && (
            <DashboardPage
              documents={documents}
              activeEntry={activeEntry}
              activities={activities}
              vectorStoreStatus={vectorStoreStatus}
              onSelectDocument={handleSelectDocument}
              onNavigate={setActiveView}
              onOpenQuickUpload={() => {
                setUploadError("");
                setQuickUploadOpen(true);
              }}
            />
          )}

          {activeView === "documents" && (
            <DocumentsPage
              documents={documents}
              activeDocumentId={activeEntry?.document.document_id || null}
              selectedFile={selectedFile}
              onSelectFile={handleSelectFile}
              onClearFile={handleClearFile}
              onUpload={handleUpload}
              isUploading={isUploading}
              uploadProgress={uploadProgress}
              stageLabel={stageLabel}
              uploadError={uploadError}
              uploadSuccess={uploadSuccess}
              onSelectDocument={handleSelectDocument}
              onRequestDeleteVectors={(documentId, title) =>
                setDeleteTarget({ documentId, title })
              }
              onNavigate={setActiveView}
            />
          )}

          {activeView === "preview" && (
            <PreviewPage
              activeEntry={activeEntry}
              isChunking={isChunking}
              chunkError={chunkError}
              onGenerateChunks={handleGenerateChunks}
              onNavigate={setActiveView}
              onOpenQuickUpload={() => {
                setUploadError("");
                setQuickUploadOpen(true);
              }}
            />
          )}

          {activeView === "chunks" && (
            <ChunksPage
              activeEntry={activeEntry}
              isChunking={isChunking}
              chunkError={chunkError}
              isEmbedding={isEmbedding}
              onGenerateChunks={handleGenerateChunks}
              onGenerateEmbeddings={handleGenerateEmbeddings}
              onNavigate={setActiveView}
              onOpenQuickUpload={() => {
                setUploadError("");
                setQuickUploadOpen(true);
              }}
            />
          )}

          {activeView === "embeddings" && (
            <EmbeddingsPage
              activeEntry={activeEntry}
              isChunking={isChunking}
              isEmbedding={isEmbedding}
              embeddingError={embeddingError}
              isIndexing={isIndexing}
              indexingError={indexingError}
              isDeletingVectors={isDeletingVectors}
              vectorStoreStatus={vectorStoreStatus}
              onGenerateChunks={handleGenerateChunks}
              onGenerateEmbeddings={handleGenerateEmbeddings}
              onIndexVectors={handleIndexVectors}
              onRequestDeleteVectors={(documentId, title) =>
                setDeleteTarget({ documentId, title })
              }
              onNavigate={setActiveView}
              onOpenQuickUpload={() => {
                setUploadError("");
                setQuickUploadOpen(true);
              }}
            />
          )}

          {activeView === "search" && (
            <SemanticSearchPage
              documents={documents}
              vectorStoreStatus={vectorStoreStatus}
              retrievalStatus={retrievalStatus}
              isReconcilingIndexes={isReconcilingIndexes}
              onRefreshVectorStatus={() => refreshVectorStatus()}
              onReconcileIndexes={handleReconcileIndexes}
              onSelectDocument={handleSelectDocument}
              onNavigate={setActiveView}
            />
          )}

          {FUTURE_MODULE_IDS.has(activeView) && (
            <FutureModulePage
              moduleId={activeView}
              documents={documents}
              onNavigate={setActiveView}
              onOpenQuickUpload={() => {
                setUploadError("");
                setQuickUploadOpen(true);
              }}
            />
          )}
        </WorkspaceShell>
      )}

      <Modal
        isOpen={quickUploadOpen}
        onClose={() => !isUploading && setQuickUploadOpen(false)}
        title="Upload Research Paper"
        subtitle="Extract page-wise text and metadata via Knowlith's PyMuPDF engine"
      >
        {uploadError && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-[#FF5A3C]/35 bg-[#FFF0EC] px-4 py-3 text-xs font-medium text-[#B82D14]"
          >
            {uploadError}
          </div>
        )}
        <PdfDropzone
          compact
          selectedFile={selectedFile}
          onSelectFile={handleSelectFile}
          onClearFile={handleClearFile}
          onUpload={handleUpload}
          isUploading={isUploading}
          uploadProgress={uploadProgress}
          stageLabel={stageLabel}
        />
      </Modal>

      <Modal
        isOpen={Boolean(deleteTarget)}
        onClose={() => !isDeletingVectors && setDeleteTarget(null)}
        title="Delete Document Vectors"
        subtitle="Remove all Qdrant points associated with this paper"
      >
        <p className="text-sm leading-relaxed text-[#454354]">
          Are you sure you want to delete all indexed Qdrant vectors for{" "}
          <strong className="text-[#111118]">{deleteTarget?.title}</strong>? Other
          documents in your Qdrant collection will not be affected, and you can
          re-index this paper later if its temporary session is still active.
        </p>
        <div className="mt-6 flex justify-end gap-2.5">
          <Button
            variant="secondary"
            size="md"
            onClick={() => setDeleteTarget(null)}
            disabled={isDeletingVectors}
          >
            Cancel
          </Button>
          <Button
            variant="danger"
            size="md"
            onClick={handleConfirmDeleteVectors}
            disabled={isDeletingVectors}
          >
            {isDeletingVectors ? "Deleting Vectors..." : "Confirm Delete"}
          </Button>
        </div>
      </Modal>

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </>
  );
}
