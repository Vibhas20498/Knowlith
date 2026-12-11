import { useRef, useState } from "react";

const MAX_FILE_SIZE_MB = 20;

export function formatFileSize(bytes) {
  if (typeof bytes !== "number" || Number.isNaN(bytes) || bytes < 0) {
    return "0 B";
  }
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function PdfDropzone({
  selectedFile,
  onSelectFile,
  onClearFile,
  onUpload,
  isUploading,
  uploadProgress,
  stageLabel,
}) {
  const inputRef = useRef(null);
  const [isDragging, setIsDragging] = useState(false);

  const handleFileChosen = (fileList) => {
    if (!fileList || fileList.length === 0 || isUploading) {
      return;
    }
    onSelectFile(fileList[0]);
  };

  const handleDragOver = (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (!isUploading) {
      setIsDragging(true);
    }
  };

  const handleDragLeave = (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (event) => {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    handleFileChosen(event.dataTransfer?.files);
  };

  const handleInputChange = (event) => {
    handleFileChosen(event.target.files);
    event.target.value = "";
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div
        role="button"
        tabIndex={0}
        onClick={() => !isUploading && inputRef.current?.click()}
        onKeyDown={(event) => {
          if ((event.key === "Enter" || event.key === " ") && !isUploading) {
            event.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition ${
          isDragging
            ? "border-indigo-500 bg-indigo-50/70"
            : "border-slate-300 bg-slate-50/70 hover:border-slate-400 hover:bg-slate-50"
        } ${isUploading ? "cursor-not-allowed opacity-70" : "cursor-pointer"}`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,application/pdf"
          onChange={handleInputChange}
          disabled={isUploading}
          className="hidden"
          aria-label="Select PDF file"
        />

        <div className="flex h-12 w-12 items-center justify-center rounded-full border border-slate-200 bg-white text-indigo-600 shadow-xs">
          <svg
            className="h-6 w-6"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            strokeWidth={1.75}
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M12 16.5V9.75m0 0l3 3m-3-3l-3 3M6.75 19.5a4.5 4.5 0 01-1.41-8.775 5.25 5.25 0 0110.233-2.33 3 3 0 013.758 3.848A3.752 3.752 0 0118 19.5H6.75z"
            />
          </svg>
        </div>

        <p className="mt-4 text-sm font-medium text-slate-900">
          Drag and drop your research paper here, or{" "}
          <span className="text-indigo-600 underline underline-offset-2">
            browse files
          </span>
        </p>
        <p className="mt-1.5 text-xs text-slate-500">
          PDF files only · Maximum size {MAX_FILE_SIZE_MB} MB · Temporary processing
        </p>
      </div>

      {selectedFile && (
        <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-indigo-200 bg-indigo-50 text-xs font-semibold text-indigo-700">
                PDF
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-slate-900">
                  {selectedFile.name}
                </p>
                <p className="text-xs text-slate-500">
                  {formatFileSize(selectedFile.size)}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5">
              {!isUploading && (
                <button
                  type="button"
                  onClick={onClearFile}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
                >
                  Remove
                </button>
              )}
              <button
                type="button"
                onClick={onUpload}
                disabled={isUploading}
                className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-medium text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isUploading ? "Processing..." : "Extract Text"}
              </button>
            </div>
          </div>

          {isUploading && (
            <div className="mt-4">
              <div className="mb-1.5 flex items-center justify-between text-xs text-slate-600">
                <span>{stageLabel}</span>
                <span className="font-medium tabular-nums">{uploadProgress}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className="h-full rounded-full bg-indigo-600 transition-all duration-200"
                  style={{ width: `${uploadProgress}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
