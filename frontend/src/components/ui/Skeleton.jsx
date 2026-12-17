export function SkeletonLine({ className = "h-4 w-full" }) {
  return (
    <div
      className={`animate-pulse rounded-lg bg-[#E5DFD3]/70 ${className}`}
      aria-hidden="true"
    />
  );
}

export function SkeletonCard() {
  return (
    <div className="rounded-2xl border border-[#E5DFD3] bg-white p-5">
      <SkeletonLine className="h-3.5 w-24" />
      <SkeletonLine className="mt-3 h-6 w-20" />
      <SkeletonLine className="mt-2 h-3 w-36" />
    </div>
  );
}
