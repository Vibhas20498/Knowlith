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

export function formatShortTime(isoOrDate) {
  if (!isoOrDate) return "";
  const date = isoOrDate instanceof Date ? isoOrDate : new Date(isoOrDate);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function formatPageRange(chunk) {
  if (!chunk?.source_pages || chunk.source_pages.length === 0) {
    return `Page ${chunk?.start_page ?? 1}`;
  }
  if (chunk.start_page === chunk.end_page) {
    return `Page ${chunk.start_page}`;
  }
  return `Pages ${chunk.start_page}–${chunk.end_page}`;
}
