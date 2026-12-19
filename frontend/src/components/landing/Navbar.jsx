import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Leaf, Menu, X } from "lucide-react";

const NAV_LINKS = [
  { label: "Home", href: "#home" },
  { label: "About", href: "#about" },
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
];

export default function Navbar() {
  const [scrolled, setScrolled] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const handleSectionClick = (e, href) => {
    e.preventDefault();
    setMenuOpen(false);
    const id = href.replace("#", "");
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <header
      className={`sticky top-0 z-50 transition-colors duration-200 ${
        scrolled
          ? "bg-white/95 backdrop-blur-md border-b border-sage-border shadow-card"
          : "bg-[#F7F8F2]/90 backdrop-blur-sm border-b border-transparent"
      }`}
    >
      <nav
        aria-label="Primary Navigation"
        className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 sm:h-[72px] flex items-center justify-between gap-4"
      >
        <a
          href="#home"
          onClick={(e) => handleSectionClick(e, "#home")}
          className="inline-flex items-center gap-2.5 shrink-0 focus:outline-none focus:ring-2 focus:ring-forest/30 rounded-lg"
        >
          <span className="h-10 w-10 rounded-xl bg-forest text-white flex items-center justify-center shadow-sm">
            <Leaf className="h-5 w-5" />
          </span>
          <span className="text-lg font-bold tracking-tight text-ink">Green Education</span>
        </a>

        {/* Desktop Nav */}
        <div className="hidden md:flex items-center gap-8">
          <ul className="flex items-center gap-7">
            {NAV_LINKS.map((item) => (
              <li key={item.href}>
                <a
                  href={item.href}
                  onClick={(e) => handleSectionClick(e, item.href)}
                  className="text-sm font-medium text-ink/80 hover:text-forest transition-colors"
                >
                  {item.label}
                </a>
              </li>
            ))}
          </ul>

          <Link
            to="/login"
            className="inline-flex items-center justify-center rounded-xl bg-forest px-5 py-2.5 text-sm font-semibold text-white hover:bg-forest-dark transition-colors shadow-sm"
          >
            Login
          </Link>
        </div>

        {/* Mobile Hamburger */}
        <button
          type="button"
          aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((prev) => !prev)}
          className="md:hidden inline-flex items-center justify-center h-10 w-10 rounded-xl border border-sage-border bg-white text-ink hover:bg-sage/60 transition-colors"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </nav>

      {/* Mobile Dropdown */}
      {menuOpen && (
        <div className="md:hidden border-t border-sage-border bg-white px-4 py-4 space-y-2 shadow-soft">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              onClick={(e) => handleSectionClick(e, item.href)}
              className="block px-3 py-2.5 rounded-xl text-sm font-medium text-ink/85 hover:bg-sage/60 hover:text-forest transition-colors"
            >
              {item.label}
            </a>
          ))}
          <div className="pt-2">
            <Link
              to="/login"
              onClick={() => setMenuOpen(false)}
              className="block w-full text-center rounded-xl bg-forest px-5 py-2.5 text-sm font-semibold text-white hover:bg-forest-dark transition-colors"
            >
              Login
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
