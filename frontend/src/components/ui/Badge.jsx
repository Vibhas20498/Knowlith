const TONE_CLASSES = {
  neutral: "border-[#E5DFD3] bg-[#F3EFE7] text-[#454354]",
  violet: "border-[#632BFF]/20 bg-[#EFE9FF] text-[#4C1FD4]",
  lime: "border-[#94CC14]/50 bg-[#EEF9CE] text-[#142204]",
  coral: "border-[#FF5A3C]/30 bg-[#FFF0EC] text-[#B82D14]",
  sky: "border-[#0EA5E9]/25 bg-[#E8F6FE] text-[#0369A1]",
  ink: "border-[#111118] bg-[#111118] text-[#FAF8F4]",
};

export default function Badge({ tone = "neutral", className = "", children }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONE_CLASSES[tone] || TONE_CLASSES.neutral} ${className}`}
    >
      {children}
    </span>
  );
}
