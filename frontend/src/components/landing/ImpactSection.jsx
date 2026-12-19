import { BookOpen, Building2, CheckSquare, Users } from "lucide-react";

const PILLARS = [
  {
    title: "Student Participation",
    description:
      "Encourages students across departments to take ownership of practical sustainability actions in their daily campus routines.",
    icon: Users,
  },
  {
    title: "Campus Environmental Activities",
    description:
      "Organizes plantation, waste segregation, water conservation and cleanliness initiatives around verified campus zones.",
    icon: Building2,
  },
  {
    title: "Measurable Contributions",
    description:
      "Provides institutions with structured submission records, location checks and transparent progress summaries.",
    icon: CheckSquare,
  },
  {
    title: "Daily Environmental Learning",
    description:
      "Pairs hands-on action with daily RAG-powered quizzes built from curated sustainability study material.",
    icon: BookOpen,
  },
];

export default function ImpactSection() {
  return (
    <section id="impact" className="py-16 sm:py-24 bg-white border-t border-sage-border/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-5 space-y-4 landing-reveal">
            <span className="inline-block text-xs font-bold uppercase tracking-widest text-forest">
              Mission &amp; Institutional Impact
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink">
              Small Actions.{" "}
              <span className="text-forest">Collective Impact.</span>
            </h2>
            <p className="text-base text-ink/75 leading-relaxed">
              Green Education helps colleges cultivate lasting
              environmental responsibility, monitor genuine participation and turn
              individual habits into visible campus stewardship.
            </p>
          </div>

          <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-5">
            {PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <div
                  key={pillar.title}
                  className="landing-reveal rounded-2xl border border-sage-border bg-cream/75 p-6 space-y-3"
                >
                  <div className="h-10 w-10 rounded-xl bg-sage text-forest flex items-center justify-center">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="text-base font-bold text-ink">{pillar.title}</h3>
                  <p className="text-sm text-ink/75 leading-relaxed">
                    {pillar.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
