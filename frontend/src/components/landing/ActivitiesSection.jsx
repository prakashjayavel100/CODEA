const ACTIVITIES = [
  {
    name: "Tree Plantation",
    category: "Biodiversity",
    description: "Plant native saplings and nurture new green cover around campus grounds.",
    image: "/images/activities/tree-plantation.png",
  },
  {
    name: "Waste Collection",
    category: "Clean Campus",
    description: "Gather scattered dry litter from shared pathways and outdoor spaces.",
    image: "/images/activities/environmental-awareness.png",
  },
  {
    name: "Waste Segregation",
    category: "Resource Recovery",
    description: "Separate biodegradable, plastic and recyclable waste into dedicated bins.",
    image: "/images/activities/waste-segregation.png",
  },
  {
    name: "Campus Cleanliness",
    category: "Stewardship",
    description: "Restore littered campus zones and document visible cleanliness improvements.",
    image: "/images/activities/campus-cleanliness.png",
  },
  {
    name: "Water Conservation",
    category: "Water Care",
    description: "Support responsible water use, drip irrigation and campus water-saving habits.",
    image: "/images/activities/water-conservation.png",
  },
  {
    name: "Plastic Collection",
    category: "Recycling",
    description: "Collect discarded single-use plastics and route them toward recycling.",
    image: "/images/activities/plastic-collection.png",
  },
  {
    name: "Composting",
    category: "Soil Health",
    description: "Convert organic leaf and food waste into nutrient-rich compost.",
    image: "/images/activities/composting.png",
  },
  {
    name: "Plant Care",
    category: "Nurture",
    description: "Water, weed and maintain existing campus saplings and garden beds.",
    image: "/images/activities/plant-care.png",
  },
];

export default function ActivitiesSection() {
  return (
    <section id="activities" className="py-16 sm:py-24 bg-[#F7F8F2]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 landing-reveal">
          <div className="max-w-2xl space-y-3">
            <span className="inline-block text-xs font-bold uppercase tracking-widest text-forest">
              Real-World Eco Activities
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-ink">
              Hands-On Environmental Stewardship
            </h2>
          </div>
          <p className="text-sm text-ink/75 max-w-md">
            Students choose practical activities across plantation, waste reduction,
            water care and campus upkeep.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {ACTIVITIES.map((activity) => (
            <article
              key={activity.name}
              className="landing-reveal group rounded-2xl bg-white border border-sage-border overflow-hidden shadow-card hover:shadow-soft hover:border-forest/30 transition-all duration-200"
            >
              <div className="aspect-[16/10] bg-sage overflow-hidden">
                <img
                  src={activity.image}
                  alt={activity.name}
                  className="h-full w-full object-cover group-hover:scale-[1.03] transition-transform duration-300"
                />
              </div>
              <div className="p-4 space-y-1.5">
                <span className="inline-block text-[11px] font-bold uppercase tracking-wider text-forest">
                  {activity.category}
                </span>
                <h3 className="text-base font-bold text-ink">{activity.name}</h3>
                <p className="text-xs text-ink/75 leading-relaxed">{activity.description}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
