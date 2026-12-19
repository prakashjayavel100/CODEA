import {
  Award,
  BookOpenCheck,
  GitCompareArrows,
  MapPin,
  ScanSearch,
  Trophy,
} from "lucide-react";

const FEATURES = [
  {
    title: "AI-Powered Verification",
    description:
      "AI analyzes submitted environmental activity photographs to evaluate whether the visual evidence supports the selected activity.",
    icon: ScanSearch,
  },
  {
    title: "GPS-Based Location Validation",
    description:
      "Geolocation metadata and campus boundary checks help verify that activities take place within the registered campus area.",
    icon: MapPin,
  },
  {
    title: "Before & After Comparison",
    description:
      "Compares before and after photographs to evaluate visible environmental improvements for applicable cleaning activities.",
    icon: GitCompareArrows,
  },
  {
    title: "Gamified Rewards",
    description:
      "Students earn activity points and unlock milestone badges for successfully verified environmental contributions.",
    icon: Award,
  },
  {
    title: "Live Leaderboard",
    description:
      "Encourages healthy campus competition with real-time rankings driven by verified environmental participation scores.",
    icon: Trophy,
  },
  {
    title: "AI-Powered Green Learning",
    description:
      "Students build sustainability awareness through daily quizzes generated from curated educational PDFs using RAG and AI.",
    icon: BookOpenCheck,
  },
];

export default function FeaturesSection() {
  return (
    <section id="features" className="py-16 sm:py-24 bg-[#F7F8F2]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="text-center max-w-2xl mx-auto space-y-3 landing-reveal">
          <span className="inline-block text-xs font-bold uppercase tracking-widest text-forest">
            Platform Capabilities
          </span>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink">
            Built for Verifiable Green Participation
          </h2>
          <p className="text-sm sm:text-base text-ink/75">
            Every module connects real-world student action with structured review and
            meaningful educational feedback.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <article
                key={feature.title}
                className="landing-reveal group rounded-2xl bg-white border border-sage-border p-6 shadow-card hover:-translate-y-1 hover:shadow-soft hover:border-forest/35 transition-all duration-200"
              >
                <div className="h-12 w-12 rounded-xl bg-sage text-forest flex items-center justify-center mb-5 group-hover:bg-forest group-hover:text-white transition-colors">
                  <Icon className="h-6 w-6" />
                </div>
                <h3 className="text-lg font-bold text-ink mb-2">{feature.title}</h3>
                <p className="text-sm text-ink/75 leading-relaxed line-clamp-3">
                  {feature.description}
                </p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
