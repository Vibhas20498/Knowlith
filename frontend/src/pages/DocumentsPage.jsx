import { useRef, useState } from "react";
import DocumentPreview from "../components/DocumentPreview";
import PdfDropzone from "../components/PdfDropzone";
import { uploadDocumentPdf } from "../services/api";

const MAX_CLIENT_BYTES = 20 * 1024 * 1024;

export default function DocumentsPage() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [stageLabel, setStageLabel] = useState("");
  const [errorMessage, setErrorMessage] = useState("");
  const [successMessage, setSuccessMessage] = useState("");
  const [extractedDocument, setExtractedDocument] = useState(null);
  const activeUploadRef = useRef(null);

  const handleSelectFile = (file) => {
    setErrorMessage("");
    setSuccessMessage("");

    if (!file) {
      return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setSelectedFile(null);
      setErrorMessage("Unsupported file type. Please choose a PDF (.pdf) document.");
      return;
    }

    if (file.size === 0) {
      setSelectedFile(null);
      setErrorMessage("The selected file is empty (0 bytes).");
      return;
    }

    if (file.size > MAX_CLIENT_BYTES) {
      setSelectedFile(null);
      setErrorMessage("File exceeds the 20 MB maximum size limit.");
      return;
    }

    setSelectedFile(file);
  };

  const handleClearFile = () => {
    setSelectedFile(null);
    setErrorMessage("");
    setSuccessMessage("");
    setUploadProgress(0);
    setStageLabel("");
  };

  const handleUpload = async () => {
    if (!selectedFile || isUploading) {
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);
    setStageLabel("Uploading PDF...");
    setErrorMessage("");
    setSuccessMessage("");

    const request = uploadDocumentPdf(selectedFile, {
      onProgress: (percent) => {
        setUploadProgress(percent);
        if (percent >= 100) {
          setStageLabel("Extracting text page by page...");
        } else {
          setStageLabel("Uploading PDF...");
        }
      },
    });
    activeUploadRef.current = request;

    try {
      const result = await request.promise;
      setExtractedDocument(result);
      setSuccessMessage(result.message || "PDF text extraction completed.");
      setSelectedFile(null);
    } catch (err) {
      setErrorMessage(err.message || "Failed to process the uploaded PDF.");
    } finally {
      activeUploadRef.current = null;
      setIsUploading(false);
    }
  };

  const handleUploadAnother = () => {
    setExtractedDocument(null);
    setSelectedFile(null);
    setErrorMessage("");
    setSuccessMessage("");
    setUploadProgress(0);
    setStageLabel("");
  };

  return (
    <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-10 sm:px-6">
      <div className="mb-8">
        <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
          Document Ingestion
        </p>
        <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          PDF Upload &amp; Text Extraction
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-600">
          Upload an academic research paper in PDF format to inspect extracted
          document metadata and page-by-page text. Files are processed temporarily
          and are not permanently stored yet.
        </p>
      </div>

      {errorMessage && (
        <div
          role="alert"
          className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          {errorMessage}
        </div>
      )}

      {successMessage && (
        <div
          role="status"
          className="mb-6 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          {successMessage}
        </div>
      )}

      {extractedDocument ? (
        <DocumentPreview
          documentData={extractedDocument}
          onUploadAnother={handleUploadAnother}
        />
      ) : (
        <PdfDropzone
          selectedFile={selectedFile}
          onSelectFile={handleSelectFile}
          onClearFile={handleClearFile}
          onUpload={handleUpload}
          isUploading={isUploading}
          uploadProgress={uploadProgress}
          stageLabel={stageLabel}
        />
      )}
    </main>
  );
}
