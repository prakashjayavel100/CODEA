import { Link } from "react-router-dom";
import { Leaf } from "lucide-react";

export default function Footer() {
  const scrollToSection = (e, id) => {
    e.preventDefault();
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <footer className="bg-white border-t border-sage-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-8 pb-10 border-b border-sage-border/70">
          <div className="md:col-span-5 space-y-3">
            <a
              href="#home"
              onClick={(e) => scrollToSection(e, "home")}
              className="inline-flex items-center gap-2.5"
            >
              <span className="h-9 w-9 rounded-xl bg-forest text-white flex items-center justify-center">
                <Leaf className="h-5 w-5" />
              </span>
              <span className="text-lg font-bold text-ink">Green Education</span>
            </a>
            <p className="text-sm text-ink/70 leading-relaxed max-w-sm">
              A sustainability learning and eco-activity platform helping students and
              campuses turn environmental awareness into measurable real-world action.
            </p>
          </div>

          <div className="md:col-span-3 space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink">
              Quick Navigation
            </h3>
            <ul className="space-y-2 text-sm text-ink/75">
              <li>
                <a
                  href="#home"
                  onClick={(e) => scrollToSection(e, "home")}
                  className="hover:text-forest transition-colors"
                >
                  Home
                </a>
              </li>
              <li>
                <a
                  href="#about"
                  onClick={(e) => scrollToSection(e, "about")}
                  className="hover:text-forest transition-colors"
                >
                  About
                </a>
              </li>
              <li>
                <a
                  href="#how-it-works"
                  onClick={(e) => scrollToSection(e, "how-it-works")}
                  className="hover:text-forest transition-colors"
                >
                  How It Works
                </a>
              </li>
              <li>
                <Link to="/login" className="hover:text-forest transition-colors font-medium text-forest">
                  Login
                </Link>
              </li>
            </ul>
          </div>

          <div className="md:col-span-4 space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-ink">
              Platform Features
            </h3>
            <ul className="space-y-2 text-sm text-ink/75">
              <li>
                <a
                  href="#features"
                  onClick={(e) => scrollToSection(e, "features")}
                  className="hover:text-forest transition-colors"
                >
                  AI-Powered Verification &amp; Comparison
                </a>
              </li>
              <li>
                <a
                  href="#features"
                  onClick={(e) => scrollToSection(e, "features")}
                  className="hover:text-forest transition-colors"
                >
                  GPS-Based Location Validation
                </a>
              </li>
              <li>
                <a
                  href="#activities"
                  onClick={(e) => scrollToSection(e, "activities")}
                  className="hover:text-forest transition-colors"
                >
                  Supported Eco Activities
                </a>
              </li>
              <li>
                <a
                  href="#impact"
                  onClick={(e) => scrollToSection(e, "impact")}
                  className="hover:text-forest transition-colors"
                >
                  Daily Green Learning &amp; Rewards
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="pt-6 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-sage-muted">
          <p>&copy; {new Date().getFullYear()} Green Education Platform. All rights reserved.</p>
          <p>Gamified Environmental Action &amp; Sustainability Learning</p>
        </div>
      </div>
    </footer>
  );
}
