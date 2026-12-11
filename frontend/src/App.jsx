import { useState } from "react";
import Navbar from "./components/Navbar";
import DocumentsPage from "./pages/DocumentsPage";
import LandingPage from "./pages/LandingPage";

export default function App() {
  const [activePage, setActivePage] = useState("overview");

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <Navbar activePage={activePage} onNavigate={setActivePage} />
      {activePage === "documents" ? (
        <DocumentsPage />
      ) : (
        <LandingPage onOpenDocuments={() => setActivePage("documents")} />
      )}
    </div>
  );
}
