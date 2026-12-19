import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Award,
  BookOpen,
  Calendar,
  CheckCircle2,
  History as HistoryIcon,
  MapPin,
  RefreshCw,
  X,
  XCircle,
} from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import VerificationBreakdown from "../components/common/VerificationBreakdown";
import CollegeMap from "../components/maps/CollegeMap";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, studentApi, studentQuizApi } from "../services/api";
import { formatCoords } from "../utils/geo";

const FILTERS = [
  { label: "All", value: "All" },
  { label: "Approved", value: "Approved" },
  { label: "Rejected", value: "Rejected" },
  { label: "Failed Verification", value: "Failed Verification" },
  { label: "Pending Retry", value: "Pending Retry" },
  { label: "Quizzes", value: "Quizzes" },
];

export default function History() {
  const { student, refreshProfile } = useAuth();
  const [items, setItems] = useState([]);
  const [quizAttempts, setQuizAttempts] = useState([]);
  const [filter, setFilter] = useState("All");
  const [selected, setSelected] = useState(null);
  const [selectedQuiz, setSelectedQuiz] = useState(null);
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState(null);
  const [error, setError] = useState("");

  const loadHistory = async (activeFilter = filter) => {
    setLoading(true);
    setError("");
    try {
      const apiFilter = activeFilter === "Quizzes" ? "All" : activeFilter;
      const [subsRes, quizRes] = await Promise.all([
        studentApi.listMySubmissions(apiFilter),
        studentQuizApi.listAttempts().catch(() => []),
      ]);
      setItems(activeFilter === "Quizzes" ? [] : subsRes || []);
      setQuizAttempts(quizRes || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load your history."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory(filter);
  }, [filter]);

  const quizPointsTotal = useMemo(
    () => quizAttempts.reduce((sum, q) => sum + (Number(q.earned_points) || 0), 0),
    [quizAttempts]
  );
  const totalPoints = Number(student?.total_points || 0);
  const activityPointsTotal = Math.max(0, totalPoints - quizPointsTotal);

  const handleRetry = async (submissionId) => {
    setRetryingId(submissionId);
    setError("");
    try {
      const updated = await studentApi.retrySubmission(submissionId);
      setItems((prev) => prev.map((it) => (it.id === submissionId ? updated : it)));
      if (selected?.id === submissionId) {
        setSelected(updated);
      }
      await refreshProfile();
    } catch (err) {
      setError(extractErrorMessage(err, "AI retry failed."));
    } finally {
      setRetryingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
            <HistoryIcon className="h-3.5 w-3.5" />
            Verification Archive
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
            My Activity &amp; Quiz History
          </h1>
          <p className="text-sm text-sage-muted mt-1">
            Inspect your GPS-verified environmental activities, completed daily quizzes, and points earned across both.
          </p>
        </div>

        <div className="flex items-center gap-2 self-start sm:self-auto">
          <button
            type="button"
            disabled={loading}
            onClick={() => loadHistory(filter)}
            className="eco-btn-secondary text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link to="/submit" className="eco-btn-primary">
            Submit New Activity
          </Link>
        </div>
      </div>

      {/* Points Breakdown Summary */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="eco-card p-4">
          <p className="text-[11px] font-semibold text-sage-muted uppercase tracking-wide">Total Points</p>
          <p className="text-2xl font-extrabold text-forest mt-1">{totalPoints} pts</p>
        </div>
        <div className="eco-card p-4">
          <p className="text-[11px] font-semibold text-sage-muted uppercase tracking-wide">Eco-Activity Points</p>
          <p className="text-2xl font-extrabold text-ink mt-1">{activityPointsTotal} pts</p>
        </div>
        <div className="eco-card p-4 bg-sage/35 border-forest/25">
          <p className="text-[11px] font-semibold text-forest uppercase tracking-wide">Quiz Points</p>
          <p className="text-2xl font-extrabold text-forest mt-1">{quizPointsTotal} pts</p>
        </div>
        <div className="eco-card p-4">
          <p className="text-[11px] font-semibold text-sage-muted uppercase tracking-wide">Quizzes Completed</p>
          <p className="text-2xl font-extrabold text-ink mt-1">{quizAttempts.length}</p>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            onClick={() => setFilter(f.value)}
            className={`rounded-full px-4 py-2 text-xs font-semibold border transition-colors ${
              filter === f.value
                ? "bg-forest text-white border-forest"
                : "bg-white text-ink border-sage-border hover:bg-sage"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {error && (
        <div className="eco-card p-4 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <p className="text-sm">{error}</p>
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading your history..." />
      ) : (
        <div className="space-y-8">
          {filter !== "Quizzes" && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-lg font-bold text-ink">
                  Eco-Activity Submissions ({items.length})
                </h2>
              </div>

              {items.length === 0 ? (
                <div className="eco-card p-8 text-center">
                  <HistoryIcon className="h-9 w-9 text-leaf mx-auto mb-2.5" />
                  <h3 className="font-display text-base font-bold text-ink">
                    No activity submissions found
                  </h3>
                  <p className="text-sm text-sage-muted mt-1 mb-4">
                    {filter === "All"
                      ? "You haven't submitted any GPS-verified environmental activities yet."
                      : `No submissions match "${filter}".`}
                  </p>
                  <Link to="/submit" className="eco-btn-primary text-xs">
                    Launch GPS Camera
                  </Link>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                  {items.map((item) => {
            const summaryReason =
              item.ai_verification_result?.reason ||
              item.rejection_reason ||
              item.gps_verification_reason;
            return (
              <div key={item.id} className="eco-card p-4 space-y-3 flex flex-col justify-between">
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-display font-bold text-ink">{item.activity_name}</h3>
                      <p className="inline-flex items-center gap-1 text-[11px] text-sage-muted mt-0.5">
                        <Calendar className="h-3 w-3" />
                        {new Date(item.created_at).toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge status={item.verification_status} />
                  </div>

                  <div className="grid grid-cols-2 gap-2.5">
                    <div>
                      <p className="text-[10px] font-bold uppercase text-sage-muted mb-1">Before</p>
                      <SubmissionPhoto
                        src={item.before_image_url}
                        alt="Before activity"
                        className="h-28 w-full rounded-xl object-cover border border-sage-border bg-sage"
                      />
                    </div>
                    <div>
                      <p className="text-[10px] font-bold uppercase text-sage-muted mb-1">After</p>
                      <SubmissionPhoto
                        src={item.after_image_url}
                        alt="After activity"
                        className="h-28 w-full rounded-xl object-cover border border-sage-border bg-sage"
                      />
                    </div>
                  </div>

                  <p className="text-xs text-ink font-medium">{item.description}</p>

                  {summaryReason && (
                    <div
                      className={`rounded-lg p-2.5 border text-xs leading-relaxed ${
                        item.verification_status === "Approved"
                          ? "bg-emerald-50/70 border-emerald-200 text-ink"
                          : item.verification_status === "Pending Retry"
                          ? "bg-amber-50/70 border-amber-200 text-amber-900"
                          : "bg-red-50/70 border-red-200 text-red-900"
                      }`}
                    >
                      <span className="font-semibold">
                        {item.verification_status === "Approved" ? "Reason: " : "Failure / Retry Reason: "}
                      </span>
                      {summaryReason}
                    </div>
                  )}

                  <div className="grid grid-cols-2 gap-2 rounded-lg bg-cream p-2.5 border border-sage-border text-[11px] text-sage-muted">
                    <span>
                      Campus Dist: <strong className="text-ink">{item.college_distance_after ?? "-"} m</strong>
                    </span>
                    <span>
                      AI Score:{" "}
                      <strong className="text-ink">
                        {(item.improvement_score ?? item.activity_verification_score ?? item.cleanliness_improvement_score) != null
                          ? `${item.improvement_score ?? item.activity_verification_score ?? item.cleanliness_improvement_score}/100`
                          : "N/A"}
                      </strong>
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-1">
                  <span className="text-xs font-bold text-forest">
                    +{item.points_awarded} pts earned
                  </span>
                  <div className="flex items-center gap-2">
                    {item.can_retry_ai && (
                      <button
                        type="button"
                        disabled={retryingId === item.id}
                        onClick={() => handleRetry(item.id)}
                        className="eco-btn-secondary text-xs py-1.5 px-3"
                      >
                        <RefreshCw
                          className={`h-3.5 w-3.5 ${retryingId === item.id ? "animate-spin" : ""}`}
                        />
                        Retry Verification
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setSelected(item)}
                      className="eco-btn-primary text-xs py-1.5 px-3"
                    >
                      Full Details
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
                </div>
              )}
            </div>
          )}

          {(filter === "All" || filter === "Quizzes") && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <BookOpen className="h-5 w-5 text-forest" />
                  <h2 className="font-display text-lg font-bold text-ink">
                    Quiz History &amp; Points ({quizAttempts.length})
                  </h2>
                </div>
                <div className="flex items-center gap-3">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-sage px-3 py-1 text-xs font-bold text-forest">
                    <Award className="h-3.5 w-3.5" />
                    +{quizPointsTotal} Quiz pts earned
                  </span>
                  <Link to="/quiz" className="text-xs font-semibold text-forest hover:underline">
                    Take Quiz &rarr;
                  </Link>
                </div>
              </div>

              {quizAttempts.length === 0 ? (
                <div className="eco-card p-8 text-center">
                  <BookOpen className="h-9 w-9 text-leaf mx-auto mb-2.5" />
                  <h3 className="font-display text-base font-bold text-ink">
                    No quiz attempts yet
                  </h3>
                  <p className="text-sm text-sage-muted mt-1 mb-4">
                    Complete environmental topic quizzes to earn extra green points.
                  </p>
                  <Link to="/quiz" className="eco-btn-primary text-xs">
                    Go to Daily Quiz
                  </Link>
                </div>
              ) : (
                <div className="eco-card overflow-hidden">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="bg-cream/80 text-xs text-sage-muted border-b border-sage-border">
                        <tr>
                          <th className="py-3 px-4 font-semibold">Topic</th>
                          <th className="py-3 px-4 font-semibold">Score</th>
                          <th className="py-3 px-4 font-semibold">Points Earned</th>
                          <th className="py-3 px-4 font-semibold">Submitted</th>
                          <th className="py-3 px-4 font-semibold text-right">Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-sage-border/60">
                        {quizAttempts.map((q) => (
                          <tr key={q.attempt_id} className="hover:bg-cream/50">
                            <td className="py-3 px-4">
                              <span className="font-bold text-forest mr-2">Day {q.day_number}</span>
                              <span className="font-medium text-ink">{q.topic}</span>
                            </td>
                            <td className="py-3 px-4 font-semibold text-ink">
                              {q.score}/{q.total_questions} ({q.accuracy_percent}%)
                            </td>
                            <td className="py-3 px-4 font-bold text-forest">
                              +{q.earned_points} pts
                            </td>
                            <td className="py-3 px-4 text-xs text-sage-muted">
                              {q.submitted_at ? new Date(q.submitted_at).toLocaleString() : "—"}
                            </td>
                            <td className="py-3 px-4 text-right">
                              <button
                                type="button"
                                onClick={() => setSelectedQuiz(q)}
                                className="eco-btn-secondary text-xs py-1.5 px-3"
                              >
                                View Answers
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {selected && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setSelected(null)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-xl font-bold text-ink">
                  {selected.activity_name} — Verification Breakdown
                </h2>
                <p className="text-xs text-sage-muted mt-0.5">
                  Submitted {new Date(selected.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={selected.verification_status} />
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
                  aria-label="Close modal"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <p className="text-xs font-bold uppercase text-forest">Before Activity</p>
                <SubmissionPhoto
                  src={selected.before_image_url}
                  alt="Before capture"
                  fit="contain"
                  zoomable={true}
                  className="h-64 w-full rounded-xl border border-sage-border bg-ink/5"
                />
                <p className="text-[11px] font-mono text-sage-muted">
                  GPS: {formatCoords(selected.before_latitude, selected.before_longitude)} · Campus Dist:{" "}
                  {selected.college_distance_before ?? "-"} m
                </p>
              </div>
              <div className="space-y-1.5">
                <p className="text-xs font-bold uppercase text-forest">After Activity</p>
                <SubmissionPhoto
                  src={selected.after_image_url}
                  alt="After capture"
                  fit="contain"
                  zoomable={true}
                  className="h-64 w-full rounded-xl border border-sage-border bg-ink/5"
                />
                <p className="text-[11px] font-mono text-sage-muted">
                  GPS: {formatCoords(selected.after_latitude, selected.after_longitude)} · Campus Dist:{" "}
                  {selected.college_distance_after ?? "-"} m
                </p>
              </div>
            </div>

            {selected.college_snapshot && (
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase text-forest inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5" />
                  Location Verification Map
                </p>
                <CollegeMap
                  collegeLat={selected.college_snapshot.latitude}
                  collegeLng={selected.college_snapshot.longitude}
                  collegeName={selected.college_snapshot.college_name}
                  radiusMeters={selected.college_snapshot.allowed_radius_meters}
                  beforePoint={{
                    latitude: selected.before_latitude,
                    longitude: selected.before_longitude,
                    distance: selected.college_distance_before,
                  }}
                  afterPoint={{
                    latitude: selected.after_latitude,
                    longitude: selected.after_longitude,
                    distance: selected.college_distance_after,
                  }}
                  heightClass="h-56"
                />
              </div>
            )}

            <VerificationBreakdown submission={selected} />
          </div>
        </div>
      )}

      {selectedQuiz && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-[2px]"
          onClick={() => setSelectedQuiz(null)}
        >
          <div
            className="bg-white rounded-2xl border border-sage-border shadow-soft max-w-3xl w-full max-h-[90vh] overflow-y-auto p-6 space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3 border-b border-sage-border pb-4">
              <div>
                <span className="inline-block rounded-full bg-sage px-3 py-0.5 text-xs font-bold text-forest mb-1.5">
                  Day {selectedQuiz.day_number} Quiz · PDF v{selectedQuiz.document_version}
                </span>
                <h2 className="font-display text-xl font-bold text-ink">{selectedQuiz.topic}</h2>
                <p className="text-xs text-sage-muted mt-0.5">
                  Submitted{" "}
                  {selectedQuiz.submitted_at
                    ? new Date(selectedQuiz.submitted_at).toLocaleString()
                    : "—"}
                </p>
              </div>
              <div className="flex items-center gap-3">
                <div className="text-right">
                  <p className="text-xs font-bold text-ink">
                    {selectedQuiz.score}/{selectedQuiz.total_questions} ({selectedQuiz.accuracy_percent}%)
                  </p>
                  <p className="text-sm font-extrabold text-forest">+{selectedQuiz.earned_points} pts</p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedQuiz(null)}
                  className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
                  aria-label="Close quiz details"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="space-y-3">
              {(selectedQuiz.results || []).map((item, idx) => (
                <div
                  key={item.question_id}
                  className={`rounded-xl border p-4 space-y-2 ${
                    item.is_correct ? "border-forest/30 bg-sage/25" : "border-red-200 bg-red-50/40"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-bold text-ink">
                      Q{idx + 1}. {item.question}
                    </p>
                    {item.is_correct ? (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-forest shrink-0">
                        <CheckCircle2 className="h-4 w-4" /> Correct
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-red-700 shrink-0">
                        <XCircle className="h-4 w-4" /> Incorrect
                      </span>
                    )}
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                    {item.options.map((opt) => {
                      const isCor = opt === item.correct_answer;
                      const isSel = opt === item.selected_answer;
                      let cls = "bg-white border-sage-border text-ink/80";
                      if (isCor) cls = "bg-sage/60 border-forest text-forest font-semibold";
                      else if (isSel && !isCor)
                        cls = "bg-red-100 border-red-300 text-red-800 font-semibold";
                      return (
                        <div key={opt} className={`px-3 py-2 rounded-lg border ${cls}`}>
                          {opt}
                          {isCor && " (Correct)"}
                          {isSel && !isCor && " (Your Choice)"}
                        </div>
                      );
                    })}
                  </div>
                  {item.explanation && (
                    <p className="text-xs text-ink/75 bg-white rounded-lg px-3 py-2 border border-sage-border">
                      {item.explanation}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
