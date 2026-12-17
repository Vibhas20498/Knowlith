import { useRef, useState } from "react";
import Badge from "./ui/Badge";
import Button from "./ui/Button";
import { UploadCloudIcon } from "./ui/Icons";
import { formatFileSize } from "../utils/formatters";

const MAX_FILE_SIZE_MB = 20;

export default function PdfDropzone({
  selectedFile,
  onSelectFile,
  onClearFile,
  onUpload,
  isUploading,
  uploadProgress,
  stageLabel,
  compact = false,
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
    <div className="rounded-2xl border border-[#E5DFD3] bg-white p-5 shadow-[var(--kw-shadow-sm)] sm:p-6">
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
        className={`group flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 text-center transition duration-200 ${
          compact ? "py-8" : "py-11"
        } ${
          isDragging
            ? "border-[#632BFF] bg-[#EFE9FF]/70 scale-[1.005]"
            : "border-[#D2C9B8] bg-[#FAF8F4] hover:border-[#632BFF]/55 hover:bg-[#EFE9FF]/25"
        } ${isUploading ? "cursor-not-allowed opacity-75" : "cursor-pointer"}`}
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

        <div
          className={`flex h-12 w-12 items-center justify-center rounded-2xl border transition duration-200 ${
            isDragging
              ? "border-[#632BFF] bg-[#632BFF] text-white"
              : "border-[#E5DFD3] bg-white text-[#632BFF] group-hover:-translate-y-0.5 group-hover:border-[#632BFF]/40"
          }`}
        >
          <UploadCloudIcon className="h-6 w-6" />
        </div>

        <p className="mt-4 font-display text-base font-semibold text-[#111118]">
          Drop your research paper PDF here, or{" "}
          <span className="text-[#632BFF] underline decoration-[#632BFF]/40 underline-offset-4">
            browse files
          </span>
        </p>
        <p className="mt-1.5 text-xs text-[#454354]">
          Validated via binary PDF signature &amp; PyMuPDF · Up to{" "}
          <span className="font-mono font-medium">{MAX_FILE_SIZE_MB} MB</span> ·
          Temporary session processing
        </p>
      </div>

      {selectedFile && (
        <div className="mt-4 rounded-xl border border-[#E5DFD3] bg-[#FAF8F4] p-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex min-w-0 items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#111118] font-mono text-xs font-semibold text-[#B8F230]">
                PDF
              </div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold text-[#111118]">
                  {selectedFile.name}
                </p>
                <div className="mt-0.5 flex items-center gap-2 font-mono text-[11px] text-[#757285]">
                  <span>{formatFileSize(selectedFile.size)}</span>
                  <span>·</span>
                  <span>Ready for extraction</span>
                </div>
              </div>
            </div>

            <div className="flex items-center gap-2">
              {!isUploading && (
                <Button variant="secondary" size="sm" onClick={onClearFile}>
                  Remove
                </Button>
              )}
              <Button
                variant="primary"
                size="sm"
                onClick={onUpload}
                disabled={isUploading}
              >
                {isUploading ? "Processing..." : "Extract Text"}
              </Button>
            </div>
          </div>

          {isUploading && (
            <div className="mt-4">
              <div className="mb-1.5 flex items-center justify-between text-xs">
                <span className="flex items-center gap-2 font-medium text-[#454354]">
                  <Badge tone="sky">In Progress</Badge>
                  {stageLabel}
                </span>
                <span className="font-mono font-semibold text-[#111118] tabular-nums">
                  {uploadProgress}%
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-[#E5DFD3]">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-[#632BFF] to-[#0EA5E9] transition-all duration-200"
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
