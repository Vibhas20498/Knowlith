export default function Navbar({ activePage, onNavigate }) {
  const navItems = [
    { id: "overview", label: "Overview" },
    { id: "documents", label: "Documents" },
  ];

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6">
        <button
          type="button"
          onClick={() => onNavigate("overview")}
          className="flex items-center gap-3 text-left focus:outline-none"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-sm font-semibold text-white shadow-xs">
            K
          </div>
          <div>
            <span className="block text-base font-semibold tracking-tight text-slate-900">
              Knowlith
            </span>
            <span className="hidden text-xs text-slate-500 sm:block">
              Research Intelligence Platform
            </span>
          </div>
        </button>

        <nav aria-label="Primary navigation" className="flex items-center gap-1.5">
          {navItems.map((item) => {
            const isActive = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`rounded-lg px-3.5 py-1.5 text-sm font-medium transition ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
