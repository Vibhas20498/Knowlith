const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

function withTimeoutSignal(externalSignal, timeoutMs) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => {
    controller.abort(new DOMException("Request timed out", "TimeoutError"));
  }, timeoutMs);

  const onExternalAbort = () => controller.abort(externalSignal.reason);
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  return {
    signal: controller.signal,
    cleanup: () => {
      window.clearTimeout(timer);
      if (externalSignal) {
        externalSignal.removeEventListener("abort", onExternalAbort);
      }
    },
  };
}

/**
 * Fetch the backend /health endpoint to verify API connectivity.
 */
export async function fetchHealthStatus(signal) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 8000);
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      signal: combinedSignal,
    });

    if (!response.ok) {
      throw new Error(`Health check failed with status ${response.status}`);
    }

    return response.json();
  } finally {
    cleanup();
  }
}

/**
 * Upload a PDF document to POST /api/v1/documents/upload using multipart FormData.
 * Tracks upload percentage via XMLHttpRequest without hardcoding Content-Type.
 */
export function uploadDocumentPdf(file, { onProgress } = {}) {
  const formData = new FormData();
  formData.append("file", file);

  const xhr = new XMLHttpRequest();

  const promise = new Promise((resolve, reject) => {
    xhr.open("POST", `${API_BASE_URL}/api/v1/documents/upload`);
    xhr.setRequestHeader("Accept", "application/json");

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        const percent = Math.min(100, Math.round((event.loaded / event.total) * 100));
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      let payload = null;
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        payload = null;
      }

      if (xhr.status >= 200 && xhr.status < 300 && payload) {
        resolve(payload);
        return;
      }

      const errorMessage =
        payload?.detail ||
        payload?.message ||
        `Upload failed with status ${xhr.status}.`;
      reject(new Error(errorMessage));
    };

    xhr.onerror = () => {
      reject(
        new Error(
          "Network error while uploading the PDF. Ensure the Knowlith backend server is running."
        )
      );
    };

    xhr.onabort = () => {
      reject(new Error("Upload was cancelled."));
    };

    // Browser automatically sets multipart/form-data boundary when sending FormData.
    xhr.send(formData);
  });

  return {
    promise,
    abort: () => xhr.abort(),
  };
}

/**
 * Trigger text chunking for a temporarily extracted document.
 */
export async function chunkDocument(documentId, { chunkSize, chunkOverlap, signal } = {}) {
  const body = {};
  if (typeof chunkSize === "number") {
    body.chunk_size = chunkSize;
  }
  if (typeof chunkOverlap === "number") {
    body.chunk_overlap = chunkOverlap;
  }

  const hasBody = Object.keys(body).length > 0;
  const response = await fetch(
    `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(documentId)}/chunk`,
    {
      method: "POST",
      headers: {
        Accept: "application/json",
        ...(hasBody ? { "Content-Type": "application/json" } : {}),
      },
      ...(hasBody ? { body: JSON.stringify(body) } : {}),
      signal,
    }
  );

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    throw new Error(
      payload?.detail || payload?.message || `Chunking failed with status ${response.status}.`
    );
  }

  return payload;
}

/**
 * Generate 384-dimensional embeddings for a chunked temporary document.
 */
export async function embedDocument(documentId, { signal } = {}) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 90000);
  try {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(documentId)}/embed`,
      {
        method: "POST",
        headers: {
          Accept: "application/json",
        },
        signal: combinedSignal,
      }
    );

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Embedding generation failed with status ${response.status}.`
      );
    }

    return payload;
  } catch (err) {
    if (err.name === "TimeoutError") {
      throw new Error(
        "Embedding request timed out after 90 seconds. Check that the backend server is running."
      );
    }
    throw err;
  } finally {
    cleanup();
  }
}

/**
 * Index a document's generated embeddings into Qdrant.
 */
export async function indexDocumentVectors(documentId, { signal } = {}) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 60000);
  try {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(documentId)}/index`,
      {
        method: "POST",
        headers: {
          Accept: "application/json",
        },
        signal: combinedSignal,
      }
    );

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Vector indexing failed with status ${response.status}.`
      );
    }

    return payload;
  } catch (err) {
    if (err.name === "TimeoutError") {
      throw new Error("Vector indexing request timed out.");
    }
    throw err;
  } finally {
    cleanup();
  }
}

/**
 * Delete all Qdrant vector points for a specific document.
 */
export async function deleteDocumentVectors(documentId, { signal } = {}) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 30000);
  try {
    const response = await fetch(
      `${API_BASE_URL}/api/v1/documents/${encodeURIComponent(documentId)}/vectors`,
      {
        method: "DELETE",
        headers: {
          Accept: "application/json",
        },
        signal: combinedSignal,
      }
    );

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Vector deletion failed with status ${response.status}.`
      );
    }

    return payload;
  } finally {
    cleanup();
  }
}

/**
 * Perform semantic similarity search over Qdrant via POST /api/v1/search.
 */
export async function searchVectorStore(
  { query, topK = 5, documentId = null },
  { signal } = {}
) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 60000);
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/search`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        query,
        top_k: topK,
        document_id: documentId || null,
      }),
      signal: combinedSignal,
    });

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Semantic search failed with status ${response.status}.`
      );
    }

    return payload;
  } catch (err) {
    if (err.name === "TimeoutError") {
      throw new Error("Semantic search timed out.");
    }
    throw err;
  } finally {
    cleanup();
  }
}

/**
 * Retrieve live Qdrant connection and collection status.
 */
export async function fetchVectorStoreStatus(signal) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 10000);
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/vector-store/status`, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      signal: combinedSignal,
    });

    if (!response.ok) {
      throw new Error(`Vector store status check failed with ${response.status}`);
    }

    return response.json();
  } finally {
    cleanup();
  }
}

/**
 * Perform Phase 6 hybrid (dense + BM25 + RRF + optional reranker) retrieval
 * via POST /api/v1/retrieval/search.
 */
export async function advancedRetrievalSearch(
  {
    query,
    topK = 5,
    candidateK = 20,
    documentId = null,
    filename = null,
    section = null,
    startPage = null,
    endPage = null,
    enableReranking = false,
    enableHybrid = true,
    maxContextTokens = null,
  },
  { signal } = {}
) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 90000);
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/retrieval/search`, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        query,
        top_k: topK,
        candidate_k: candidateK,
        document_id: documentId || null,
        filename: filename || null,
        section: section || null,
        start_page: startPage ?? null,
        end_page: endPage ?? null,
        enable_reranking: Boolean(enableReranking),
        enable_hybrid: Boolean(enableHybrid),
        max_context_tokens: maxContextTokens ?? null,
      }),
      signal: combinedSignal,
    });

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Retrieval search failed with status ${response.status}.`
      );
    }

    return payload;
  } catch (err) {
    if (err.name === "TimeoutError") {
      throw new Error("Retrieval search timed out.");
    }
    throw err;
  } finally {
    cleanup();
  }
}

/**
 * Retrieve Phase 6 dense, BM25, sync, and reranker status.
 */
export async function fetchRetrievalStatus(signal) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 10000);
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/retrieval/status`, {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      signal: combinedSignal,
    });

    if (!response.ok) {
      throw new Error(`Retrieval status check failed with ${response.status}`);
    }

    return response.json();
  } finally {
    cleanup();
  }
}

/**
 * Reconcile SQLite FTS5 lexical index with Qdrant points via
 * POST /api/v1/retrieval/reconcile.
 */
export async function reconcileRetrievalIndexes({ signal } = {}) {
  const { signal: combinedSignal, cleanup } = withTimeoutSignal(signal, 60000);
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/retrieval/reconcile`, {
      method: "POST",
      headers: {
        Accept: "application/json",
      },
      signal: combinedSignal,
    });

    let payload = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }

    if (!response.ok) {
      throw new Error(
        payload?.detail ||
          payload?.message ||
          `Index reconciliation failed with status ${response.status}.`
      );
    }

    return payload;
  } finally {
    cleanup();
  }
}

export { API_BASE_URL };
