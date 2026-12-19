import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import StreakAndBadgesSection from "../components/dashboard/StreakAndBadgesSection";
import {
  AlertCircle,
  ArrowRight,
  Award,
  Camera,
  CheckCircle2,
  Leaf,
  MapPin,
  Medal,
  Sparkles,
  Sprout,
  Trophy,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import ProgressBar from "../components/common/ProgressBar";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, studentApi } from "../services/api";

export default function StudentDashboard() {
  const { setStudent } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const res = await studentApi.getDashboard();
        if (active) {
          setData(res);
          if (res?.student) setStudent(res.student);
        }
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Could not load student dashboard."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [setStudent]);

  if (loading) {
    return <LoadingSpinner label="Loading your sustainability dashboard..." />;
  }

  if (error) {
    return (
      <div className="eco-card p-6 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
        <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  const { student, college, stats, progress, recent_activities, leaderboard_preview, daily_motivation } = data;
  const nextBadge = progress?.next_badge;

  const statCards = [
    {
      label: "Total Points Earned",
      value: stats.total_points,
      suffix: "approved points",
      icon: Sprout,
      tone: "bg-emerald-50 text-forest",
    },
    {
      label: "Activities Completed",
      value: stats.completed_activities,
      suffix: "auto-verified",
      icon: CheckCircle2,
      tone: "bg-sage text-forest",
    },
    {
      label: "Badges Earned",
      value: stats.badges_earned,
      suffix: "unlocked",
      icon: Award,
      tone: "bg-amber-50 text-amber-700",
    },
    {
      label: "Current Leaderboard Rank",
      value: `#${stats.current_rank || "-"}`,
      suffix: stats.pending_retry_submissions > 0 ? `${stats.pending_retry_submissions} pending retry` : "campus standing",
      icon: Trophy,
      tone: "bg-emerald-50 text-forest",
    },
  ];

  return (
    <div className="space-y-6">
      {/* A. Welcome Section */}
      <section className="relative overflow-hidden rounded-2xl border border-sage-border bg-forest text-white shadow-card">
        <img
          src="/images/banner-forest.png"
          alt="Campus greenery banner"
          className="absolute inset-0 h-full w-full object-cover opacity-35"
        />
        <div className="relative z-10 p-6 sm:p-8 flex flex-col md:flex-row md:items-center md:justify-between gap-6">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 border border-white/25 px-3 py-1 text-xs font-medium text-emerald-50 mb-3">
              <Leaf className="h-3.5 w-3.5" />
              {progress.current_level} · {student.college_name}
            </span>
            <h1 className="font-display text-2xl sm:text-3xl font-bold leading-tight">
              Welcome back, {student.full_name}!
            </h1>
            <p className="mt-2 text-sm sm:text-base text-emerald-50/90">
              Capture real-world before-and-after environmental actions with your GPS camera inside your campus perimeter to earn instant AI-verified eco points.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 shrink-0">
            <Link
              to="/submit"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-forest hover:bg-emerald-50 transition-colors"
            >
              <Camera className="h-4 w-4" />
              <span>Open GPS Camera</span>
            </Link>
            <Link
              to="/activities"
              className="inline-flex items-center gap-2 rounded-xl bg-white/15 border border-white/30 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/25 transition-colors"
            >
              <span>Eco Activities</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* B. Four Overview Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {statCards.map(({ label, value, suffix, icon: Icon, tone }) => (
          <div key={label} className="eco-card p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-sage-muted">{label}</p>
              <p className="font-display text-2xl font-bold text-ink mt-1.5">{value}</p>
              <p className="text-xs text-sage-muted mt-1">{suffix}</p>
            </div>
            <div className={`h-10 w-10 rounded-xl flex items-center justify-center ${tone}`}>
              <Icon className="h-5 w-5" />
            </div>
          </div>
        ))}
      </section>

      {/* My Green Streak, Streak Calendar & Achievement Badges */}
      <StreakAndBadgesSection streakSummary={data.streak_summary} />

      {/* C. Progress Bar & G. College Location Card + F. Daily Motivation */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="eco-card p-6 lg:col-span-2 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-lg font-bold text-ink">Environmental Progress</h2>
              <p className="text-xs text-sage-muted mt-0.5">
                {stats.completed_activities} verified eco-activities completed
              </p>
            </div>
            <Link to="/badges" className="text-xs font-semibold text-forest hover:underline">
              View Badges &amp; Points →
            </Link>
          </div>

          {nextBadge ? (
            <div className="rounded-xl bg-sage/50 border border-sage-border p-4 flex flex-col sm:flex-row sm:items-center gap-4">
              <img
                src={nextBadge.image_url}
                alt={nextBadge.badge_name}
                className="h-14 w-14 rounded-full bg-white p-1 border border-sage-border shrink-0"
              />
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <p className="text-sm font-semibold text-ink">
                    Next Badge: {nextBadge.badge_name}
                  </p>
                  <span className="text-xs font-semibold text-forest">
                    {nextBadge.progress_percent}%
                  </span>
                </div>
                <p className="text-xs text-sage-muted mb-2.5">{nextBadge.description}</p>
                <ProgressBar
                  value={nextBadge.progress_percent}
                  label="Badge Progress"
                  rightLabel={nextBadge.progress_label}
                />
              </div>
            </div>
          ) : (
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-sm text-forest font-medium">
              All available sustainability badges unlocked!
            </div>
          )}

          {/* G. Registered College & Geofence Info */}
          <div className="rounded-xl border border-sage-border bg-cream/70 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-3">
              <div className="h-9 w-9 rounded-lg bg-forest/10 text-forest flex items-center justify-center shrink-0">
                <MapPin className="h-4.5 w-4.5" />
              </div>
              <div>
                <p className="text-sm font-semibold text-ink">{college?.college_name || student.college_name}</p>
                <p className="text-xs text-sage-muted">
                  {college?.address ? `${college.address}, ${college.city}` : `${student.city}, ${student.state}`}
                </p>
                {college?.latitude != null && (
                  <p className="text-[11px] font-mono text-sage-muted mt-0.5">
                    Campus Center: {Number(college.latitude).toFixed(4)}, {Number(college.longitude).toFixed(4)} · Permitted Zone: {Math.round(college.allowed_radius_meters || 300)}m
                  </p>
                )}
              </div>
            </div>
            <Link to="/submit" className="eco-btn-secondary text-xs shrink-0">
              Launch GPS Camera
            </Link>
          </div>
        </div>

        <div className="eco-card p-6 bg-gradient-to-br from-white to-sage/40 flex flex-col justify-between">
          <div>
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest mb-3">
              <Sparkles className="h-4 w-4" />
              Daily Environmental Awareness
            </div>
            <blockquote className="text-sm sm:text-base font-medium text-ink leading-relaxed">
              &ldquo;{daily_motivation}&rdquo;
            </blockquote>
          </div>
          <p className="text-xs text-sage-muted mt-4 pt-3 border-t border-sage-border">
            Featured challenge: <span className="font-semibold text-forest">Campus Cleanliness</span> (+75 pts)
          </p>
        </div>
      </section>

      {/* D. Recent Approved Activities & E. Leaderboard Preview */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="eco-card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-bold text-ink">Recent Approved Activities</h2>
            <Link to="/history" className="text-xs font-semibold text-forest hover:underline">
              Full History →
            </Link>
          </div>

          {recent_activities.length === 0 ? (
            <div className="rounded-xl border border-dashed border-sage-border bg-cream/60 p-8 text-center">
              <Sprout className="h-8 w-8 text-leaf mx-auto mb-2" />
              <p className="text-sm font-semibold text-ink">No approved activities yet</p>
              <p className="text-xs text-sage-muted mt-1 mb-4">
                Capture Before &amp; After GPS photos inside your campus perimeter to earn instant AI-verified points.
              </p>
              <Link to="/submit" className="eco-btn-primary text-xs">
                Capture First Activity
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {recent_activities.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-4 rounded-xl border border-sage-border p-3 hover:bg-cream/60 transition-colors"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex -space-x-2 shrink-0">
                      <SubmissionPhoto
                        src={item.before_image_url}
                        alt="Before"
                        className="h-12 w-12 rounded-lg object-cover border-2 border-white shadow-sm"
                      />
                      <SubmissionPhoto
                        src={item.after_image_url}
                        alt="After"
                        className="h-12 w-12 rounded-lg object-cover border-2 border-white shadow-sm"
                      />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink truncate">{item.activity_name}</p>
                      <p className="text-xs text-sage-muted truncate">{item.description}</p>
                      <p className="text-[11px] text-sage-muted mt-0.5">
                        {new Date(item.created_at).toLocaleDateString()}
                        {item.cleanliness_improvement_score != null &&
                          ` · AI Score: ${item.cleanliness_improvement_score}/100`}
                      </p>
                    </div>
                  </div>
                  <span className="shrink-0 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-bold text-forest">
                    +{item.points_awarded} pts
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="eco-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-bold text-ink">Top 3 Leaderboard</h2>
            <Link to="/leaderboard" className="text-xs font-semibold text-forest hover:underline">
              Full Board →
            </Link>
          </div>

          {leaderboard_preview.length === 0 ? (
            <p className="text-sm text-sage-muted">No leaderboard entries yet.</p>
          ) : (
            <div className="space-y-3">
              {leaderboard_preview.map((entry) => {
                const medalColors = {
                  1: "bg-amber-100 text-amber-800 border-amber-300",
                  2: "bg-slate-100 text-slate-700 border-slate-300",
                  3: "bg-orange-100 text-orange-800 border-orange-300",
                };
                return (
                  <div
                    key={entry.student_record_id}
                    className={`flex items-center justify-between gap-3 rounded-xl border p-3 ${
                      entry.is_current_student
                        ? "border-forest bg-sage/50"
                        : "border-sage-border bg-white"
                    }`}
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <span
                        className={`h-7 w-7 rounded-full border text-xs font-bold flex items-center justify-center shrink-0 ${
                          medalColors[entry.rank] || "bg-sage text-forest border-sage-border"
                        }`}
                      >
                        {entry.rank <= 3 ? <Medal className="h-3.5 w-3.5" /> : entry.rank}
                      </span>
                      <Avatar name={entry.full_name} src={entry.avatar_url} size="sm" />
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-ink truncate">{entry.full_name}</p>
                        <p className="text-[11px] text-sage-muted truncate">
                          {entry.department_or_class}
                        </p>
                      </div>
                    </div>
                    <span className="text-xs font-bold text-forest shrink-0">
                      {entry.total_points} pts
                    </span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
