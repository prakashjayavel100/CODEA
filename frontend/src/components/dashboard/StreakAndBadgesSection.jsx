import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Award, CheckCircle2, Flame, Lock, Sparkles, Target, Trophy } from "lucide-react";
import { studentApi } from "../../services/api";
import ProgressBar from "../common/ProgressBar";
import StreakCalendar from "../common/StreakCalendar";

export default function StreakAndBadgesSection({ streakSummary }) {
  const [calendarData, setCalendarData] = useState(null);
  const [calLoading, setCalLoading] = useState(false);

  const loadMonth = async (monthStr = null) => {
    setCalLoading(true);
    try {
      const res = await studentApi.getStreakCalendar(monthStr);
      setCalendarData(res);
    } catch {
      // Leave calendar gracefully hidden if unavailable
    } finally {
      setCalLoading(false);
    }
  };

  useEffect(() => {
    loadMonth(null);
  }, []);

  if (!streakSummary) return null;

  const {
    current_streak = 0,
    longest_streak = 0,
    total_qualifying_days = 0,
    total_badges_earned = 0,
    today_status = "pending",
    today_tasks = [],
    next_milestone = null,
    streak_badges = [],
  } = streakSummary;

  const recentlyEarned = streak_badges.filter((b) => {
    if (!b.earned || !b.awarded_at) return false;
    const diffMs = Date.now() - new Date(b.awarded_at).getTime();
    return diffMs >= 0 && diffMs <= 24 * 60 * 60 * 1000;
  });

  return (
    <div className="space-y-6">
      {/* Celebratory Notification for Recently Unlocked Achievement Badges */}
      {recentlyEarned.length > 0 && (
        <div className="eco-card p-4 sm:p-5 border-2 border-forest/35 bg-gradient-to-r from-emerald-50 via-sage/50 to-amber-50/60 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <img
              src={recentlyEarned[0].image_url}
              alt={recentlyEarned[0].badge_name}
              className="h-14 w-14 object-contain shrink-0"
            />
            <div>
              <span className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wide text-forest">
                <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                Achievement Unlocked!
              </span>
              <p className="font-display font-bold text-ink text-base">
                {recentlyEarned.map((b) => b.badge_name).join(" & ")}
              </p>
              <p className="text-xs text-sage-muted">
                Earned automatically through your verified environmental activities and daily quizzes.
              </p>
            </div>
          </div>
          <Link to="/badges" className="eco-btn-primary text-xs shrink-0 self-start sm:self-center">
            View All Badges
          </Link>
        </div>
      )}

      {/* My Green Streak + Visual Streak Calendar */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="eco-card p-6 lg:col-span-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
                <Flame className="h-3.5 w-3.5" />
                Daily Consistency
              </span>
              <h2 className="font-display text-xl font-bold text-ink mt-0.5">
                My Green Streak
              </h2>
            </div>
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold border ${
                today_status === "completed"
                  ? "bg-emerald-50 text-forest border-emerald-200"
                  : today_status === "partial"
                  ? "bg-amber-50 text-amber-800 border-amber-200"
                  : "bg-cream text-sage-muted border-sage-border"
              }`}
            >
              Today:{" "}
              {today_status === "completed"
                ? "Completed"
                : today_status === "partial"
                ? "Partially Completed"
                : "In Progress"}
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-xl bg-sage/50 border border-sage-border p-3 text-center">
              <p className="text-[11px] font-semibold text-forest">Current Streak</p>
              <p className="font-display text-2xl font-extrabold text-forest mt-0.5">
                {current_streak} {current_streak === 1 ? "Day" : "Days"}
              </p>
            </div>
            <div className="rounded-xl bg-cream border border-sage-border p-3 text-center">
              <p className="text-[11px] font-semibold text-sage-muted">Longest Streak</p>
              <p className="font-display text-2xl font-extrabold text-ink mt-0.5">
                {longest_streak}d
              </p>
            </div>
            <div className="rounded-xl bg-cream border border-sage-border p-3 text-center">
              <p className="text-[11px] font-semibold text-sage-muted">Qualifying Days</p>
              <p className="font-display text-2xl font-extrabold text-ink mt-0.5">
                {total_qualifying_days}
              </p>
            </div>
            <div className="rounded-xl bg-cream border border-sage-border p-3 text-center">
              <p className="text-[11px] font-semibold text-sage-muted">Badges Earned</p>
              <p className="font-display text-2xl font-extrabold text-ink mt-0.5">
                {total_badges_earned}
              </p>
            </div>
          </div>

          {/* Today's Required Task Progress */}
          <div className="rounded-xl bg-cream border border-sage-border p-4 space-y-2.5">
            <p className="text-xs font-bold uppercase tracking-wide text-forest flex items-center gap-1.5">
              <Target className="h-3.5 w-3.5" />
              Today&apos;s Required Task Progress
            </p>
            <div className="space-y-2">
              {today_tasks.map((t) => (
                <div
                  key={t.key}
                  className="flex items-center justify-between gap-3 rounded-lg bg-white px-3 py-2 border border-sage-border text-xs"
                >
                  <div className="flex items-center gap-2">
                    <CheckCircle2
                      className={`h-4 w-4 shrink-0 ${t.completed ? "text-forest" : "text-slate-300"}`}
                    />
                    <span className="font-semibold text-ink">{t.label}</span>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <span className={`font-bold ${t.completed ? "text-forest" : "text-amber-700"}`}>
                      {t.completed_count}/{t.required_count}
                    </span>
                    {!t.completed && (
                      <Link
                        to={t.key === "completed_quiz" ? "/quiz" : "/submit"}
                        className="text-forest font-semibold hover:underline"
                      >
                        {t.key === "completed_quiz" ? "Take Quiz" : "Submit"}
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Next Badge Milestone */}
          {next_milestone && (
            <div className="rounded-xl bg-sage/40 border border-sage-border p-4 flex items-center gap-4">
              <img
                src={next_milestone.image_url}
                alt={next_milestone.badge_name}
                className="h-14 w-14 object-contain shrink-0"
              />
              <div className="flex-1 min-w-0 space-y-1.5">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-bold text-ink">
                    Next Achievement: {next_milestone.badge_name}
                  </span>
                  <span className="font-semibold text-forest">
                    {next_milestone.days_remaining}d left
                  </span>
                </div>
                <ProgressBar value={next_milestone.progress_percent} />
                <p className="text-[11px] text-sage-muted">{next_milestone.message}</p>
              </div>
            </div>
          )}
        </div>

        {/* Streak Calendar Card */}
        <div className="eco-card p-6 lg:col-span-6 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-display text-lg font-bold text-ink">Daily Streak Calendar</h3>
              <p className="text-xs text-sage-muted">
                Tracks every qualifying day, partial completion, and missed requirement.
              </p>
            </div>
          </div>
          <StreakCalendar
            calendarData={calendarData}
            onMonthChange={loadMonth}
            loading={calLoading}
          />
        </div>
      </section>

      {/* My Achievement Badges — Exact Uploaded Artwork */}
      <section className="eco-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
              <Trophy className="h-3.5 w-3.5" />
              Streak &amp; Monthly Milestones
            </span>
            <h2 className="font-display text-xl font-bold text-ink mt-0.5">
              My Achievement Badges
            </h2>
          </div>
          <Link to="/badges" className="text-xs font-semibold text-forest hover:underline">
            Open Full Badges Page &rarr;
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {streak_badges.map((badge) => (
            <div
              key={badge.slug}
              className={`rounded-2xl border p-4 flex flex-col justify-between gap-3 transition-shadow ${
                badge.earned
                  ? "bg-emerald-50/45 border-forest/35 shadow-card"
                  : "bg-cream/60 border-sage-border"
              }`}
            >
              <div className="flex flex-col items-center text-center space-y-2.5">
                <div className="relative">
                  <img
                    src={badge.image_url}
                    alt={badge.badge_name}
                    className="h-24 w-24 object-contain transition-all"
                  />
                </div>

                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                    badge.earned
                      ? "bg-forest text-white"
                      : "bg-white text-sage-muted border border-sage-border"
                  }`}
                >
                  {badge.earned ? (
                    <>
                      <Award className="h-3 w-3" /> Earned
                    </>
                  ) : (
                    <>
                      <Lock className="h-3 w-3" /> Locked
                    </>
                  )}
                </span>

                <h3 className="font-display font-bold text-sm text-ink">{badge.badge_name}</h3>
                <p className="text-xs text-sage-muted leading-relaxed">{badge.description}</p>
              </div>

              <div className="pt-2 border-t border-sage-border/70">
                {badge.earned ? (
                  <p className="text-[11px] font-medium text-forest text-center">
                    Earned on{" "}
                    {badge.awarded_at ? new Date(badge.awarded_at).toLocaleDateString() : "Verified"}
                  </p>
                ) : (
                  <ProgressBar
                    value={badge.progress_percent}
                    label="Progress"
                    rightLabel={badge.progress_label}
                  />
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
