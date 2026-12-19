import { Link } from "react-router-dom";
import { ArrowRight, BookOpenCheck, Compass, MapPin, ScanSearch, ShieldCheck } from "lucide-react";

export default function HeroSection() {
  const scrollToFeatures = () => {
    const el = document.getElementById("features");
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <section
      id="home"
      className="relative pt-10 pb-16 sm:pt-14 sm:pb-24 lg:pt-16 lg:pb-28 overflow-hidden"
    >
      {/* Subtle organic background accents */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 -right-24 h-96 w-96 rounded-full bg-leaf/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-forest/10 blur-3xl"
      />

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          {/* Editorial Copy */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full bg-sage border border-sage-border px-3.5 py-1.5 text-xs font-semibold text-forest">
              <ShieldCheck className="h-3.5 w-3.5" />
              AI-Powered Campus Sustainability Platform
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-[3.4rem] font-extrabold tracking-tight text-ink leading-[1.1]">
              Turn Green Actions{" "}
              <span className="text-forest">Into Real Impact.</span>
            </h1>

            <p className="text-base sm:text-lg text-ink/75 leading-relaxed max-w-xl">
              Empowering students to protect the environment through AI-powered
              verification, real-world environmental activities and gamified
              sustainability learning.
            </p>

            <div className="flex flex-wrap items-center gap-3.5 pt-1">
              <button
                type="button"
                onClick={scrollToFeatures}
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-sage-border bg-white px-6 py-3.5 text-sm font-semibold text-forest hover:bg-sage/70 transition-colors shadow-card"
              >
                <Compass className="h-4 w-4" />
                Explore Platform
              </button>

              <Link
                to="/login"
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-forest px-6 py-3.5 text-sm font-semibold text-white hover:bg-forest-dark transition-colors shadow-soft"
              >
                Get Started
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="pt-4 border-t border-sage-border/80 grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs font-medium text-sage-muted">
              <div className="flex items-center gap-2">
                <ScanSearch className="h-4 w-4 text-forest shrink-0" />
                <span>Before &amp; After Image Analysis</span>
              </div>
              <div className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-forest shrink-0" />
                <span>Campus Geofence Checks</span>
              </div>
              <div className="flex items-center gap-2">
                <BookOpenCheck className="h-4 w-4 text-forest shrink-0" />
                <span>Daily RAG Eco Quizzes</span>
              </div>
            </div>
          </div>

          {/* Curated Environmental Showcase */}
          <div className="lg:col-span-6">
            <div className="relative rounded-2xl bg-white border border-sage-border p-3 sm:p-4 shadow-soft">
              <div className="relative aspect-[16/11] rounded-xl overflow-hidden bg-sage">
                <img
                  src="/images/banner-forest.png"
                  alt="Green campus nature canopy"
                  className="h-full w-full object-cover"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-[#1E3325]/65 via-transparent to-transparent" />
                <div className="absolute bottom-4 left-4 right-4 text-white">
                  <p className="text-xs font-semibold uppercase tracking-wider text-leaf-soft">
                    Real-World Action · Measurable Evidence
                  </p>
                  <p className="text-sm sm:text-base font-bold mt-0.5">
                    Campus Plantation, Waste Segregation &amp; Cleanliness Drives
                  </p>
                </div>
              </div>

              {/* Paired Activity Snapshots */}
              <div className="grid grid-cols-2 gap-3 mt-3">
                <div className="rounded-xl border border-sage-border bg-cream/70 p-2.5 flex items-center gap-3">
                  <img
                    src="/images/activities/tree-plantation.png"
                    alt="Tree plantation sapling care"
                    className="h-14 w-14 rounded-lg object-cover shrink-0"
                  />
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-ink truncate">Tree Plantation</p>
                    <p className="text-[11px] text-sage-muted mt-0.5 leading-snug">
                      Location &amp; image evidence review
                    </p>
                  </div>
                </div>

                <div className="rounded-xl border border-sage-border bg-cream/70 p-2.5 flex items-center gap-3 landing-hero-float">
                  <img
                    src="/images/activities/campus-cleanliness.png"
                    alt="Students cleaning campus grounds"
                    className="h-14 w-14 rounded-lg object-cover shrink-0"
                  />
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-ink truncate">Campus Cleanliness</p>
                    <p className="text-[11px] text-sage-muted mt-0.5 leading-snug">
                      Before &amp; after comparison
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
