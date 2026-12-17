import { CloseIcon, SearchIcon } from "./Icons";

export default function Input({
  value,
  onChange,
  placeholder = "Search...",
  onClear,
  className = "",
  ...props
}) {
  return (
    <div className={`relative flex items-center ${className}`}>
      <SearchIcon className="pointer-events-none absolute left-3 h-4 w-4 text-[#757285]" />
      <input
        type="text"
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        className="w-full rounded-xl border border-[#E5DFD3] bg-white py-2 pr-9 pl-9 text-sm text-[#111118] placeholder:text-[#757285] transition focus:border-[#632BFF] focus:ring-2 focus:ring-[#632BFF]/15 focus:outline-none"
        {...props}
      />
      {value && onClear && (
        <button
          type="button"
          onClick={onClear}
          aria-label="Clear search"
          className="absolute right-2.5 rounded-md p-1 text-[#757285] hover:bg-[#F3EFE7] hover:text-[#111118]"
        >
          <CloseIcon className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}
