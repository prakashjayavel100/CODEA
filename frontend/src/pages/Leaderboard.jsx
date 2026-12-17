import { useEffect, useState } from "react";
import { AlertCircle, Crown, Globe, Medal, RefreshCw, Trophy, Users } from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import { extractErrorMessage, studentApi } from "../services/api";

export default function Leaderboard() {
  const [data, setData] = useState(null);
  const [scope, setScope] = useState("college");
  const [includeDemo, setIncludeDemo] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadLeaderboard = async (activeScope = scope, demoFlag = includeDemo) => {
    setLoading(true);
    setError("");
    try {
      const res = await studentApi.getLeaderboard(activeScope, demoFlag);
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load the leaderboard."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLeaderboard(scope, includeDemo);
  }, [scope, includeDemo]);

  if (loading && !data) {
    return <LoadingSpinner label="Loading live sustainability rankings..." />;
  }

  if (error) {
    return (
      <div className="eco-card p-6 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
        <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  const entries = data?.entries || [];
  const topThree = entries.slice(0, 3);

  const podiumStyle = {
    1: {
      card: "border-amber-300 bg-gradient-to-b from-amber-50/90 to-white",
      badge: "bg-amber-100 text-amber-800 border-amber-300",
      label: "1st Place · Gold",
    },
    2: {
      card: "border-slate-300 bg-gradient-to-b from-slate-50 to-white",
      badge: "bg-slate-100 text-slate-700 border-slate-300",
      label: "2nd Place · Silver",
    },
    3: {
      card: "border-orange-300 bg-gradient-to-b from-orange-50/80 to-white",
      badge: "bg-orange-100 text-orange-800 border-orange-300",
      label: "3rd Place · Bronze",
    },
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
            <Trophy className="h-3.5 w-3.5" />
            Live Standings
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
            Sustainability Leaderboard
          </h1>
          <p className="text-sm text-sage-muted mt-1">
            Automatically recalculated from verified points stored in MongoDB Atlas.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setScope((s) => (s === "college" ? "global" : "college"))}
            className="eco-btn-secondary text-xs"
          >
            <Globe className="h-4 w-4" />
            {scope === "college" ? "My College Leaderboard" : "Inter-College View"}
          </button>

          {(data?.includes_demo_accounts || !includeDemo) && (
            <button
              type="button"
              onClick={() => setIncludeDemo((v) => !v)}
              className="eco-btn-secondary text-xs"
            >
              <Users className="h-4 w-4" />
              {includeDemo ? "Showing Real + Demo Accounts" : "Showing Real Students Only"}
            </button>
          )}

          <button
            type="button"
            onClick={() => loadLeaderboard(scope, includeDemo)}
            className="eco-btn-secondary text-xs"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      <div className="eco-card p-5 bg-forest text-white flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="h-11 w-11 rounded-xl bg-white/15 flex items-center justify-center">
            <Crown className="h-6 w-6 text-amber-200" />
          </div>
          <div>
            <p className="text-xs text-emerald-100">
              {scope === "college" ? "Your Campus Standing" : "Overall Standing"}
            </p>
            <p className="font-display text-lg font-bold">
              {data?.current_student_rank
                ? `Rank #${data.current_student_rank} out of ${data.total_students} students`
                : `${data?.total_students || 0} students ranked`}
            </p>
          </div>
        </div>
        {data?.includes_demo_accounts && (
          <span className="inline-flex items-center rounded-full bg-white/15 border border-white/25 px-3 py-1 text-xs font-medium text-emerald-50">
            Demo accounts are clearly marked with a Demo badge
          </span>
        )}
      </div>

      {topThree.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {topThree.map((entry) => {
            const style = podiumStyle[entry.rank];
            return (
              <div
                key={entry.student_record_id}
                className={`eco-card p-5 border-2 ${style.card} ${
                  entry.is_current_student ? "ring-2 ring-forest/30" : ""
                }`}
              >
                <div className="flex items-center justify-between mb-4">
                  <span className={`inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-bold ${style.badge}`}>
                    <Medal className="h-3.5 w-3.5" />
                    {style.label}
                  </span>
                  {entry.is_demo && (
                    <span className="rounded-full bg-slate-100 border border-slate-300 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                      Demo
                    </span>
                  )}
                </div>

                <div className="flex items-center gap-3.5">
                  <Avatar name={entry.full_name} src={entry.avatar_url} size="lg" />
                  <div className="min-w-0">
                    <p className="font-display font-bold text-ink truncate">
                      {entry.full_name}
                      {entry.is_current_student && " (You)"}
                    </p>
                    <p className="text-xs text-sage-muted truncate">{entry.college_name}</p>
                    <p className="text-xs text-sage-muted truncate">{entry.department_or_class}</p>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-sage-border flex items-center justify-between text-xs">
                  <span className="font-bold text-forest text-sm">{entry.total_points} pts</span>
                  <span className="text-sage-muted">{entry.completed_activities} activities</span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div className="eco-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-sage-border bg-sage/40 text-xs font-bold uppercase tracking-wide text-sage-muted">
                <th className="py-3.5 px-4">Rank</th>
                <th className="py-3.5 px-4">Student</th>
                <th className="py-3.5 px-4 hidden md:table-cell">College</th>
                <th className="py-3.5 px-4 hidden sm:table-cell">Department / Class</th>
                <th className="py-3.5 px-4 text-right">Activities</th>
                <th className="py-3.5 px-4 text-right">Points</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-sage-border text-sm">
              {entries.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-10 text-center text-sage-muted">
                    No students found for this view.
                  </td>
                </tr>
              ) : (
                entries.map((entry) => {
                  const rowHighlight =
                    entry.is_current_student
                      ? "bg-sage/45"
                      : entry.rank === 1
                      ? "bg-amber-50/40"
                      : entry.rank === 2
                      ? "bg-slate-50/60"
                      : entry.rank === 3
                      ? "bg-orange-50/35"
                      : "bg-white";

                  return (
                    <tr key={entry.student_record_id} className={`${rowHighlight} hover:bg-cream/80 transition-colors`}>
                      <td className="py-3.5 px-4 font-display font-bold text-ink">#{entry.rank}</td>
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-3">
                          <Avatar name={entry.full_name} src={entry.avatar_url} size="sm" />
                          <div className="min-w-0">
                            <p className="font-semibold text-ink flex items-center gap-1.5 flex-wrap">
                              <span>{entry.full_name}</span>
                              {entry.is_current_student && (
                                <span className="rounded-full bg-forest px-2 py-0.5 text-[10px] font-semibold text-white">
                                  You
                                </span>
                              )}
                              {entry.is_demo && (
                                <span className="rounded-full bg-slate-100 border border-slate-300 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                                  Demo
                                </span>
                              )}
                            </p>
                            <p className="text-xs text-sage-muted md:hidden">{entry.college_name}</p>
                          </div>
                        </div>
                      </td>
                      <td className="py-3.5 px-4 text-sage-muted hidden md:table-cell">
                        {entry.college_name}
                      </td>
                      <td className="py-3.5 px-4 text-sage-muted hidden sm:table-cell">
                        {entry.department_or_class}
                      </td>
                      <td className="py-3.5 px-4 text-right font-medium text-ink">
                        {entry.completed_activities}
                      </td>
                      <td className="py-3.5 px-4 text-right font-bold text-forest">
                        {entry.total_points}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
