import { useEffect, useRef, useState } from "react";
import { ChevronDownIcon } from "./Icons";

export default function Dropdown({
  value,
  options,
  onChange,
  placeholder = "Select item...",
  label = "Selector",
  className = "",
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);

  const selectedOption = options.find((opt) => opt.value === value) || null;

  useEffect(() => {
    const handleOutsideClick = (event) => {
      if (containerRef.current && !containerRef.current.contains(event.target)) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={isOpen}
        aria-label={label}
        onClick={() => setIsOpen((prev) => !prev)}
        className="flex w-full items-center justify-between gap-2.5 rounded-xl border border-[#E5DFD3] bg-white px-3 py-1.5 text-left text-xs font-medium text-[#111118] transition hover:border-[#D2C9B8] focus-visible:outline-2 focus-visible:outline-[#632BFF]"
      >
        <span className="truncate">
          {selectedOption ? selectedOption.label : placeholder}
        </span>
        <ChevronDownIcon
          className={`h-3.5 w-3.5 shrink-0 text-[#757285] transition-transform duration-150 ${
            isOpen ? "rotate-180" : ""
          }`}
        />
      </button>

      {isOpen && (
        <ul
          role="listbox"
          className="absolute right-0 z-40 mt-1.5 max-h-64 w-64 overflow-y-auto rounded-xl border border-[#E5DFD3] bg-white p-1.5 shadow-[var(--kw-shadow-lg)]"
        >
          {options.length === 0 ? (
            <li className="px-3 py-2 text-xs text-[#757285]">
              No papers uploaded in this session
            </li>
          ) : (
            options.map((opt) => {
              const isSelected = opt.value === value;
              return (
                <li key={opt.value}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    onClick={() => {
                      onChange(opt.value);
                      setIsOpen(false);
                    }}
                    className={`flex w-full flex-col rounded-lg px-3 py-2 text-left transition ${
                      isSelected
                        ? "bg-[#EFE9FF] text-[#4C1FD4]"
                        : "text-[#111118] hover:bg-[#F3EFE7]"
                    }`}
                  >
                    <span className="truncate text-xs font-medium">{opt.label}</span>
                    {opt.sublabel && (
                      <span className="truncate font-mono text-[11px] text-[#757285]">
                        {opt.sublabel}
                      </span>
                    )}
                  </button>
                </li>
              );
            })
          )}
        </ul>
      )}
    </div>
  );
}
