import { useEffect, useState } from "react";
import { AlertCircle, Award, CheckCircle2, Lock, Sparkles } from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import ProgressBar from "../components/common/ProgressBar";
import { extractErrorMessage, studentApi } from "../services/api";

export default function Badges() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await studentApi.getMyBadges();
        if (active) setData(res);
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Unable to load badges and achievements."));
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
    return <LoadingSpinner label="Loading your badges and milestones..." />;
  }

  if (error) {
    return (
      <div className="eco-card p-6 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
        <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  const levelProgress = data.next_level_points
    ? Math.min(100, Math.round((data.total_points / data.next_level_points) * 100))
    : 100;

  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <Award className="h-3.5 w-3.5" />
          Milestones &amp; Recognition
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          Badges &amp; Points
        </h1>
        <p className="text-sm text-sage-muted mt-1">
          Badges unlock automatically when your verified eco-activities and daily quizzes achieve streak and monthly milestones.
        </p>
      </div>

      <div className="eco-card p-6 bg-gradient-to-r from-forest to-forest-light text-white grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
        <div>
          <p className="text-xs text-emerald-100">Total Earned Points</p>
          <p className="font-display text-4xl font-bold mt-1">{data.total_points} pts</p>
          <p className="text-xs text-emerald-100 mt-1">
            {data.completed_activities} verified eco-activities completed
          </p>
        </div>

        <div className="md:col-span-2 bg-white/10 border border-white/20 rounded-xl p-4 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-sm font-bold">
              <Sparkles className="h-4 w-4 text-amber-200" />
              Current Level: {data.current_level}
            </span>
            <span className="text-xs text-emerald-100">
              {data.next_level_points
                ? `${data.total_points} / ${data.next_level_points} pts to next level`
                : "Maximum level reached"}
            </span>
          </div>
          <div className="h-2.5 w-full rounded-full bg-white/20 overflow-hidden">
            <div
              className="h-full rounded-full bg-amber-300 transition-all duration-300"
              style={{ width: `${levelProgress}%` }}
            />
          </div>
        </div>
      </div>

      {data.next_badge && (
        <div className="eco-card p-6">
          <h2 className="font-display text-lg font-bold text-ink mb-3">Next Badge in Reach</h2>
          <div className="flex flex-col sm:flex-row sm:items-center gap-4 rounded-xl bg-sage/45 border border-sage-border p-4">
            <img
              src={data.next_badge.image_url}
              alt={data.next_badge.badge_name}
              className="h-20 w-20 rounded-xl object-contain bg-white/90 p-1.5 border border-sage-border shrink-0"
            />
            <div className="flex-1 min-w-0">
              <p className="font-display font-bold text-ink">{data.next_badge.badge_name}</p>
              <p className="text-xs text-sage-muted mb-2.5">{data.next_badge.description}</p>
              <ProgressBar
                value={data.next_badge.progress_percent}
                label="Progress"
                rightLabel={data.next_badge.progress_label}
              />
            </div>
          </div>
        </div>
      )}

      <section className="space-y-4">
        <h2 className="font-display text-lg font-bold text-ink">
          Earned Badges ({data.earned_badges.length})
        </h2>

        {data.earned_badges.length === 0 ? (
          <div className="eco-card p-6 text-sm text-sage-muted">
            Complete all required daily tasks for 1 qualifying day to earn the{" "}
            <strong className="text-ink">DAILY SPROUT</strong> badge!
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {data.earned_badges.map((badge) => (
              <div key={badge.id} className="eco-card p-5 border-forest/30 bg-emerald-50/35 flex flex-col justify-between gap-4">
                <div className="flex items-start gap-4">
                  <img
                    src={badge.image_url}
                    alt={badge.badge_name}
                    className="h-20 w-20 rounded-xl object-contain bg-white p-1.5 border border-forest/30 shrink-0"
                  />
                  <div>
                    <span className="inline-flex items-center gap-1 text-[11px] font-bold text-forest mb-1">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Unlocked
                    </span>
                    <h3 className="font-display font-bold text-ink">{badge.badge_name}</h3>
                    <p className="text-xs text-sage-muted mt-1">{badge.description}</p>
                  </div>
                </div>
                {badge.awarded_at && (
                  <p className="text-[11px] text-sage-muted border-t border-sage-border pt-2.5">
                    Earned on {new Date(badge.awarded_at).toLocaleDateString()}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="font-display text-lg font-bold text-ink">
          Locked Badges ({data.locked_badges.length})
        </h2>

        {data.locked_badges.length === 0 ? (
          <div className="eco-card p-6 text-sm text-forest font-medium">
            All sustainability badges have been unlocked!
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {data.locked_badges.map((badge) => (
              <div key={badge.id} className="eco-card p-5 bg-white/80 space-y-4">
                <div className="flex items-start gap-4">
                  <img
                    src={badge.image_url}
                    alt={badge.badge_name}
                    className="h-20 w-20 rounded-xl object-contain bg-white p-1.5 border border-sage-border shrink-0"
                  />
                  <div>
                    <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-sage-muted mb-1">
                      <Lock className="h-3 w-3" />
                      Locked
                    </span>
                    <h3 className="font-display font-bold text-ink">{badge.badge_name}</h3>
                    <p className="text-xs text-sage-muted mt-1">{badge.description}</p>
                  </div>
                </div>
                <ProgressBar
                  value={badge.progress_percent}
                  label="Requirement Progress"
                  rightLabel={badge.progress_label}
                />
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
