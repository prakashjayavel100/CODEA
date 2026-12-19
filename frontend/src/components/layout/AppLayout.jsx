import { useState } from "react";
import { Outlet } from "react-router-dom";
import { Leaf, Menu } from "lucide-react";
import Sidebar from "./Sidebar";

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);

  return (
    <div className="min-h-screen lg:h-screen lg:overflow-hidden bg-cream flex flex-col lg:flex-row">
      <header className="sticky top-0 z-20 flex items-center justify-between bg-white border-b border-sage-border px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2">
          <div className="h-8 w-8 rounded-lg bg-forest text-white flex items-center justify-center">
            <Leaf className="h-4 w-4" />
          </div>
          <span className="font-display font-bold text-ink text-base">
            Green Education
          </span>
        </div>
        <button
          type="button"
          onClick={() => setSidebarOpen(true)}
          className="rounded-lg border border-sage-border p-2 text-ink hover:bg-sage"
          aria-label="Open menu"
        >
          <Menu className="h-5 w-5" />
        </button>
      </header>

      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <main className="flex-1 min-w-0 lg:h-screen lg:overflow-y-auto px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <div className="mx-auto max-w-6xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
