import { Link } from "react-router-dom";
import { ArrowRight, Sprout } from "lucide-react";

export default function CallToAction() {
  return (
    <section className="py-16 sm:py-20 bg-[#F7F8F2]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="landing-reveal relative overflow-hidden rounded-2xl bg-gradient-to-br from-[#1B5235] via-[#246B45] to-[#2F7D4E] px-6 py-12 sm:px-12 sm:py-16 text-white shadow-soft">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-12 -bottom-12 h-64 w-64 rounded-full bg-leaf/20 blur-2xl"
          />

          <div className="relative max-w-2xl space-y-5">
            <span className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3.5 py-1 text-xs font-semibold text-white">
              <Sprout className="h-3.5 w-3.5" />
              Ready to Participate
            </span>

            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight leading-tight">
              Your Campus. Your Actions. A Greener Future.
            </h2>

            <p className="text-base text-white/85 leading-relaxed">
              Start contributing to a cleaner, greener and more sustainable environment.
            </p>

            <div className="pt-2">
              <Link
                to="/login"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-white px-6 py-3.5 text-sm font-bold text-forest hover:bg-sage transition-colors shadow-sm"
              >
                Get Started
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
