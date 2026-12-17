const VARIANT_CLASSES = {
  primary:
    "bg-[#632BFF] text-white hover:bg-[#501CE6] shadow-xs active:translate-y-px",
  ink:
    "bg-[#111118] text-[#FAF8F4] hover:bg-[#232332] shadow-xs active:translate-y-px",
  lime:
    "bg-[#B8F230] text-[#142204] hover:bg-[#A6E01C] shadow-xs active:translate-y-px",
  secondary:
    "border border-[#E5DFD3] bg-white text-[#111118] hover:border-[#D2C9B8] hover:bg-[#F3EFE7]/70 active:translate-y-px",
  ghost:
    "text-[#454354] hover:bg-[#F3EFE7] hover:text-[#111118]",
  danger:
    "border border-[#FF5A3C]/30 bg-[#FFF0EC] text-[#B82D14] hover:bg-[#FFE3DC]",
};

const SIZE_CLASSES = {
  sm: "px-3 py-1.5 text-xs rounded-lg gap-1.5",
  md: "px-4 py-2 text-sm rounded-xl gap-2",
  lg: "px-5 py-2.5 text-sm rounded-xl gap-2",
};

export default function Button({
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  children,
  ...props
}) {
  return (
    <button
      type={type}
      className={`inline-flex items-center justify-center font-medium transition duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#632BFF] disabled:cursor-not-allowed disabled:opacity-55 ${VARIANT_CLASSES[variant] || VARIANT_CLASSES.primary} ${SIZE_CLASSES[size] || SIZE_CLASSES.md} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}
