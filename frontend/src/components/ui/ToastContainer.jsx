import { CloseIcon } from "./Icons";

const TOAST_STYLES = {
  success: "border-[#94CC14]/60 bg-[#EEF9CE] text-[#142204]",
  error: "border-[#FF5A3C]/40 bg-[#FFF0EC] text-[#B82D14]",
  info: "border-[#0EA5E9]/35 bg-[#E8F6FE] text-[#0369A1]",
};

export default function ToastContainer({ toasts, onDismiss }) {
  if (!toasts || toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2.5 sm:right-6 sm:bottom-6"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`kw-page-enter pointer-events-auto flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs font-medium shadow-[var(--kw-shadow-md)] ${
            TOAST_STYLES[toast.tone] || TOAST_STYLES.info
          }`}
        >
          <span className="leading-relaxed">{toast.message}</span>
          <button
            type="button"
            onClick={() => onDismiss(toast.id)}
            aria-label="Dismiss notification"
            className="shrink-0 rounded-md p-0.5 opacity-70 transition hover:opacity-100"
          >
            <CloseIcon className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
    </div>
  );
}
