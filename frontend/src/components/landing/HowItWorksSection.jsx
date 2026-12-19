import { ArrowRight, Award, Camera, ClipboardList, Cpu } from "lucide-react";

const STEPS = [
  {
    number: "01",
    title: "Choose an Activity",
    description:
      "Students select an environmental activity such as tree planting, waste collection, waste segregation or campus cleanliness.",
    icon: ClipboardList,
  },
  {
    number: "02",
    title: "Capture Evidence",
    description:
      "Students capture the required before and after photographs directly through the platform with location metadata.",
    icon: Camera,
  },
  {
    number: "03",
    title: "AI Verification",
    description:
      "The platform evaluates submitted evidence using image analysis alongside applicable campus GPS location validation.",
    icon: Cpu,
  },
  {
    number: "04",
    title: "Earn Rewards",
    description:
      "After verification succeeds, students receive points and badges, and their campus leaderboard ranking updates.",
    icon: Award,
  },
];

export default function HowItWorksSection() {
  return (
    <section id="how-it-works" className="py-16 sm:py-24 bg-white border-y border-sage-border/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="text-center max-w-2xl mx-auto space-y-3 landing-reveal">
          <span className="inline-block text-xs font-bold uppercase tracking-widest text-forest">
            How It Works
          </span>
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink">
            From Real-World Action to Verified Recognition
          </h2>
          <p className="text-sm sm:text-base text-ink/75">
            A clear four-step workflow keeps participation simple for students and
            transparent for institutions.
          </p>
        </div>

        {/* Desktop Horizontal Timeline / Mobile Vertical Timeline */}
        <div className="relative grid grid-cols-1 lg:grid-cols-4 gap-6 lg:gap-5">
          {STEPS.map((step, index) => {
            const Icon = step.icon;
            const hasNext = index < STEPS.length - 1;
            return (
              <div key={step.number} className="relative flex flex-col lg:block landing-reveal">
                <div className="h-full rounded-2xl border border-sage-border bg-cream/60 p-6 hover:border-forest/35 transition-colors">
                  <div className="flex items-center justify-between mb-5">
                    <span className="inline-flex items-center justify-center h-11 w-11 rounded-xl bg-forest text-white shadow-sm">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="text-xs font-extrabold tracking-widest text-forest bg-sage px-3 py-1 rounded-full">
                      STEP {step.number}
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-ink mb-2">{step.title}</h3>
                  <p className="text-sm text-ink/75 leading-relaxed">{step.description}</p>
                </div>

                {/* Connector indicator */}
                {hasNext && (
                  <>
                    <div
                      aria-hidden="true"
                      className="hidden lg:flex absolute -right-4 top-1/2 -translate-y-1/2 z-10 h-7 w-7 rounded-full bg-white border border-sage-border text-forest items-center justify-center shadow-sm"
                    >
                      <ArrowRight className="h-3.5 w-3.5" />
                    </div>
                    <div
                      aria-hidden="true"
                      className="lg:hidden mx-auto my-2 h-5 w-0.5 bg-sage-border"
                    />
                  </>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
