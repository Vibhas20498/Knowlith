export default function EmptyState({
  icon,
  title,
  description,
  action,
  className = "",
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border border-dashed border-[#D2C9B8] bg-white/80 px-6 py-12 text-center ${className}`}
    >
      {icon && (
        <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-[#E5DFD3] bg-[#F3EFE7] text-[#632BFF]">
          {icon}
        </div>
      )}
      <h3 className="mt-4 font-display text-base font-semibold text-[#111118]">
        {title}
      </h3>
      {description && (
        <p className="mt-1.5 max-w-md text-sm leading-relaxed text-[#454354]">
          {description}
        </p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
