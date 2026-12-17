import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  Leaf,
  Sparkles,
  X,
} from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { extractErrorMessage, studentApi } from "../services/api";

const DIFFICULTY_STYLES = {
  Easy: "bg-emerald-50 text-forest border-emerald-200",
  Medium: "bg-amber-50 text-amber-800 border-amber-200",
  Hard: "bg-orange-50 text-orange-800 border-orange-200",
};

export default function EcoActivities() {
  const navigate = useNavigate();
  const [activities, setActivities] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await studentApi.listActivities();
        if (active) setActivities(res);
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Failed to load eco activities."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <LoadingSpinner label="Loading eco activities..." />;
  }

  if (error) {
    return (
      <div className="eco-card p-6 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
        <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <Leaf className="h-3.5 w-3.5" />
          Real-World Campus Challenges
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          Eco Activities
        </h1>
        <p className="text-sm text-sage-muted mt-1">
          Select an environmental activity, perform it within your campus geofence, and capture Before &amp; After GPS photographs.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-6">
        {activities.map((activity) => (
          <article
            key={activity.id}
            className={`eco-card overflow-hidden flex flex-col justify-between ${
              activity.is_primary ? "ring-2 ring-forest/30" : ""
            }`}
          >
            <div>
              <div className="relative h-48 w-full overflow-hidden bg-sage">
                <img
                  src={activity.image_url}
                  alt={activity.activity_name}
                  className="h-full w-full object-cover transition-transform duration-300 hover:scale-[1.03]"
                />
                {activity.is_primary && (
                  <span className="absolute top-3 left-3 inline-flex items-center gap-1 rounded-full bg-forest px-3 py-1 text-[11px] font-semibold text-white shadow-sm">
                    <Sparkles className="h-3 w-3" />
                    Primary Workflow
                  </span>
                )}
                <span className="absolute top-3 right-3 rounded-full bg-white/95 px-3 py-1 text-xs font-bold text-forest shadow-sm">
                  +{activity.points} pts
                </span>
              </div>

              <div className="p-5">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <h2 className="font-display text-lg font-bold text-ink">
                    {activity.activity_name}
                  </h2>
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                      DIFFICULTY_STYLES[activity.difficulty] || DIFFICULTY_STYLES.Easy
                    }`}
                  >
                    {activity.difficulty}
                  </span>
                </div>
                <p className="text-sm text-sage-muted line-clamp-3 leading-relaxed">
                  {activity.description}
                </p>
              </div>
            </div>

            <div className="px-5 pb-5 pt-2 flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => setSelected(activity)}
                className="eco-btn-secondary flex-1"
              >
                View Details
              </button>
              <button
                type="button"
                onClick={() => navigate(`/submit?activityId=${activity.id}`)}
                className="eco-btn-primary px-4"
              >
                <span>Submit</span>
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </article>
        ))}
      </div>

      {selected && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setSelected(null)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-2xl w-full max-h-[90vh] overflow-y-auto"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="relative h-64 w-full bg-sage">
              <img
                src={selected.image_url}
                alt={selected.activity_name}
                className="h-full w-full object-cover"
              />
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="absolute top-4 right-4 rounded-full bg-white/90 p-2 text-ink hover:bg-white shadow-sm"
                aria-label="Close details"
              >
                <X className="h-5 w-5" />
              </button>
              <div className="absolute bottom-4 left-4 flex items-center gap-2">
                <span className="rounded-full bg-forest px-3.5 py-1 text-xs font-bold text-white shadow-sm">
                  +{selected.points} Points
                </span>
                <span className="rounded-full bg-white/95 px-3 py-1 text-xs font-semibold text-ink shadow-sm">
                  {selected.difficulty}
                </span>
              </div>
            </div>

            <div className="p-6 sm:p-7 space-y-5">
              <div>
                <h2 className="font-display text-2xl font-bold text-ink">
                  {selected.activity_name}
                </h2>
                <p className="text-sm text-sage-muted mt-2 leading-relaxed">
                  {selected.description}
                </p>
              </div>

              <div>
                <h3 className="text-xs font-bold uppercase tracking-wide text-forest mb-2.5">
                  Instructions
                </h3>
                <ul className="space-y-2">
                  {(selected.instructions || []).map((step, idx) => (
                    <li key={idx} className="flex items-start gap-2.5 text-sm text-ink">
                      <CheckCircle2 className="h-4 w-4 text-leaf shrink-0 mt-0.5" />
                      <span>{step}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl bg-sage/55 border border-sage-border p-4">
                <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-forest mb-1">
                  <ClipboardCheck className="h-4 w-4" />
                  Required Evidence
                </div>
                <p className="text-sm text-ink">{selected.required_proof}</p>
              </div>

              <div className="flex flex-col sm:flex-row justify-end gap-3 pt-2 border-t border-sage-border">
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="eco-btn-secondary"
                >
                  Close
                </button>
                <button
                  type="button"
                  onClick={() => navigate(`/submit?activityId=${selected.id}`)}
                  className="eco-btn-primary"
                >
                  <span>Open GPS Camera &amp; Submit</span>
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
