const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

/**
 * Fetch the backend /health endpoint to verify API connectivity.
 */
export async function fetchHealthStatus(signal) {
  const response = await fetch(`${API_BASE_URL}/health`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`);
  }

  return response.json();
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

export { API_BASE_URL };
