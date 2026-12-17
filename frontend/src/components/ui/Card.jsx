export default function Card({
  className = "",
  interactive = false,
  children,
  ...props
}) {
  return (
    <div
      className={`rounded-2xl border border-[#E5DFD3] bg-white shadow-[var(--kw-shadow-sm)] ${
        interactive
          ? "transition duration-200 hover:-translate-y-0.5 hover:border-[#D2C9B8] hover:shadow-[var(--kw-shadow-md)]"
          : ""
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}
