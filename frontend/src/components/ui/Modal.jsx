import { useEffect } from "react";
import { CloseIcon } from "./Icons";

export default function Modal({ isOpen, onClose, title, subtitle, children }) {
  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKey = (event) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#111118]/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="kw-modal-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="kw-page-enter w-full max-w-xl rounded-2xl border border-[#E5DFD3] bg-[#FAF8F4] p-6 shadow-[var(--kw-shadow-lg)]">
        <div className="flex items-start justify-between gap-4 border-b border-[#E5DFD3] pb-4">
          <div>
            <h2
              id="kw-modal-title"
              className="font-display text-lg font-semibold text-[#111118]"
            >
              {title}
            </h2>
            {subtitle && (
              <p className="mt-0.5 text-xs text-[#454354]">{subtitle}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1.5 text-[#757285] transition hover:bg-[#F3EFE7] hover:text-[#111118]"
          >
            <CloseIcon className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5">{children}</div>
      </div>
    </div>
  );
}
