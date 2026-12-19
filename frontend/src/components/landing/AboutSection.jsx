import { AlertTriangle, CheckCircle2 } from "lucide-react";

const CHALLENGES = [
  "Environmental awareness does not always translate into consistent real-world action.",
  "Students need structured motivation and recognition to participate in sustainability efforts.",
  "Institutions need a transparent, organized way to monitor student environmental participation.",
];

const SOLUTIONS = [
  "Real-world environmental activities tailored for college campuses.",
  "AI-powered image verification to evaluate submitted activity photographs.",
  "Location-based campus validation to support responsible on-site participation.",
  "Student engagement built around points, achievement badges and live leaderboards.",
  "Ongoing environmental education through daily quizzes powered by curated curricula.",
];

export default function AboutSection() {
  return (
    <section id="about" className="py-16 sm:py-24 bg-white border-y border-sage-border/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl space-y-3 landing-reveal">
          <span className="inline-block text-xs font-bold uppercase tracking-widest text-forest">
            About the Platform
          </span>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink">
            Making Sustainability Measurable.
          </h2>
          <p className="text-base text-ink/75 leading-relaxed">
            Our platform encourages students to participate in meaningful environmental
            activities and makes their efforts measurable through AI-powered
            verification, location validation and gamified rewards.
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
          {/* Problem & Solution Cards */}
          <div className="lg:col-span-7 space-y-5 landing-reveal">
            <div className="rounded-2xl border border-sage-border bg-cream/70 p-6 space-y-4">
              <div className="flex items-center gap-2.5 text-ink">
                <AlertTriangle className="h-5 w-5 text-amber-700 shrink-0" />
                <h3 className="text-lg font-bold">Why Traditional Drives Fall Short</h3>
              </div>
              <ul className="space-y-2.5">
                {CHALLENGES.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-sm text-ink/80">
                    <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-amber-700 shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-forest/25 bg-sage/45 p-6 space-y-4">
              <div className="flex items-center gap-2.5 text-forest">
                <CheckCircle2 className="h-5 w-5 shrink-0" />
                <h3 className="text-lg font-bold text-ink">How Green Education Solves It</h3>
              </div>
              <ul className="space-y-2.5">
                {SOLUTIONS.map((item) => (
                  <li key={item} className="flex items-start gap-2.5 text-sm text-ink/85">
                    <CheckCircle2 className="h-4 w-4 text-forest shrink-0 mt-0.5" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Editorial Environmental Visual */}
          <div className="lg:col-span-5 landing-reveal">
            <div className="rounded-2xl border border-sage-border bg-cream p-3 shadow-card">
              <div className="aspect-[4/3] rounded-xl overflow-hidden bg-sage">
                <img
                  src="/images/activities/environmental-awareness.png"
                  alt="Students learning and collaborating on environmental sustainability"
                  className="h-full w-full object-cover"
                />
              </div>
              <div className="p-3 pt-4">
                <p className="text-sm font-bold text-ink">
                  Designed for Colleges &amp; Campus Eco Clubs
                </p>
                <p className="text-xs text-sage-muted mt-1 leading-relaxed">
                  Institutions configure their campus boundary once, onboard students,
                  and track verified green actions alongside daily climate education.
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
