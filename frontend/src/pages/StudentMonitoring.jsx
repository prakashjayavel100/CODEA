import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  Award,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Coins,
  Eye,
  Filter,
  Flame,
  Lock,
  MapPin,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCheck,
  XCircle,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import ProgressBar from "../components/common/ProgressBar";
import StatusBadge from "../components/common/StatusBadge";
import StreakCalendar from "../components/common/StreakCalendar";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import VerificationBreakdown from "../components/common/VerificationBreakdown";
import CollegeMap from "../components/maps/CollegeMap";
import { adminMonitoringApi, extractErrorMessage, studentApi } from "../services/api";
import { formatCoords } from "../utils/geo";

const DETAIL_TABS = [
  { id: "overview", label: "Overview", icon: UserCheck },
  { id: "activities", label: "Environmental Activities", icon: Activity },
  { id: "ai", label: "AI Verification", icon: ShieldCheck },
  { id: "quizzes", label: "Daily Quizzes", icon: BookOpen },
  { id: "points", label: "Points History", icon: Coins },
  { id: "streak", label: "Streak Calendar", icon: Flame },
  { id: "badges", label: "Achievement Badges", icon: Award },
];

export default function StudentMonitoring() {
  const [students, setStudents] = useState([]);
  const [activitiesList, setActivitiesList] = useState([]);
  const [badgesList, setBadgesList] = useState([]);
  const [streakConfig, setStreakConfig] = useState({
    required_eco_activities: 1,
    required_quizzes: 1,
    timezone: "Asia/Kolkata",
  });
  const [configOpen, setConfigOpen] = useState(false);
  const [savingConfig, setSavingConfig] = useState(false);

  // Filters
  const [filters, setFilters] = useState({
    search: "",
    department: "All",
    activity_slug: "All",
    submission_status: "All",
    quiz_status: "All",
    streak_filter: "All",
    badge_slug: "All",
    date_from: "",
    date_to: "",
  });

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // Selected Student Detail
  const [selectedStudentId, setSelectedStudentId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const [calMonth, setCalMonth] = useState(null);

  const loadReferenceAndStudents = async (activeFilters = filters) => {
    setLoading(true);
    setError("");
    try {
      const cleanParams = {};
      Object.entries(activeFilters).forEach(([k, v]) => {
        if (v && v !== "All") cleanParams[k] = v;
      });
      const [monRes, actRes, badgeRes] = await Promise.all([
        adminMonitoringApi.listStudents(cleanParams),
        activitiesList.length ? Promise.resolve(activitiesList) : studentApi.listActivities(),
        badgesList.length ? Promise.resolve(badgesList) : studentApi.listAllBadges(),
      ]);
      setStudents(monRes.students || []);
      if (monRes.streak_config) setStreakConfig(monRes.streak_config);
      if (!activitiesList.length) setActivitiesList(actRes || []);
      if (!badgesList.length) setBadgesList(badgeRes || []);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load student activity monitoring data."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReferenceAndStudents(filters);
  }, []);

  const departments = useMemo(() => {
    const s = new Set(students.map((st) => st.department_or_class).filter(Boolean));
    return ["All", ...Array.from(s)];
  }, [students]);

  const handleApplyFilters = (e) => {
    e?.preventDefault();
    loadReferenceAndStudents(filters);
  };

  const handleResetFilters = () => {
    const reset = {
      search: "",
      department: "All",
      activity_slug: "All",
      submission_status: "All",
      quiz_status: "All",
      streak_filter: "All",
      badge_slug: "All",
      date_from: "",
      date_to: "",
    };
    setFilters(reset);
    loadReferenceAndStudents(reset);
  };

  const loadStudentDetail = async (studentId, monthOverride = null) => {
    setSelectedStudentId(studentId);
    setDetailLoading(true);
    setError("");
    try {
      const params = {};
      if (filters.date_from) params.date_from = filters.date_from;
      if (filters.date_to) params.date_to = filters.date_to;
      if (monthOverride) params.month = monthOverride;
      const res = await adminMonitoringApi.getStudentDetail(studentId, params);
      setDetail(res);
      if (!monthOverride) {
        setCalMonth(res.streaks?.calendar?.month || null);
      }
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load complete student history."));
    } finally {
      setDetailLoading(false);
    }
  };

  const handleSaveStreakConfig = async (e) => {
    e.preventDefault();
    setSavingConfig(true);
    setError("");
    setNotice("");
    try {
      const updated = await adminMonitoringApi.updateStreakConfig({
        required_eco_activities: Number(streakConfig.required_eco_activities),
        required_quizzes: Number(streakConfig.required_quizzes),
      });
      setStreakConfig(updated);
      setNotice(
        `Daily streak requirement updated: ${updated.required_eco_activities} eco-activity & ${updated.required_quizzes} quiz per qualifying day (${updated.timezone}).`
      );
      setConfigOpen(false);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not update daily streak rules."));
    } finally {
      setSavingConfig(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
            <Eye className="h-3.5 w-3.5" />
            Complete Audit &amp; Progress Inspector
          </span>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
            Student Activity Monitoring
          </h1>
          <p className="text-sm text-sage-muted mt-1">
            Inspect every student&apos;s eco-activities, YOLO &amp; AI verifications, daily quizzes, points ledger, streak calendar, and badges.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setConfigOpen((o) => !o)}
          className="eco-btn-secondary text-xs self-start sm:self-auto"
        >
          <Settings className="h-4 w-4" />
          Daily Streak Rules ({streakConfig.required_eco_activities} Eco + {streakConfig.required_quizzes} Quiz)
        </button>
      </div>

      {error && (
        <div className="eco-card p-4 border-red-200 bg-red-50 text-red-700 text-sm">
          {error}
        </div>
      )}

      {notice && (
        <div className="eco-card p-4 border-emerald-200 bg-emerald-50 text-forest text-sm font-medium">
          {notice}
        </div>
      )}

      {/* Configurable Daily Completion Rules */}
      {configOpen && (
        <form onSubmit={handleSaveStreakConfig} className="eco-card p-5 space-y-4 border-forest/30 bg-sage/30">
          <div>
            <h2 className="font-display font-bold text-ink text-base">
              Configure Daily Qualifying Tasks ({streakConfig.timezone})
            </h2>
            <p className="text-xs text-sage-muted mt-0.5">
              A day qualifies toward a student&apos;s streak only when all required tasks configured below are completed.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1">
                Required Approved Eco-Activities / Day
              </label>
              <input
                type="number"
                min={0}
                max={10}
                value={streakConfig.required_eco_activities}
                onChange={(e) =>
                  setStreakConfig((p) => ({ ...p, required_eco_activities: e.target.value }))
                }
                className="eco-input"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink mb-1">
                Required Completed Quizzes / Day
              </label>
              <input
                type="number"
                min={0}
                max={10}
                value={streakConfig.required_quizzes}
                onChange={(e) =>
                  setStreakConfig((p) => ({ ...p, required_quizzes: e.target.value }))
                }
                className="eco-input"
              />
            </div>
            <div className="flex gap-2">
              <button type="submit" disabled={savingConfig} className="eco-btn-primary text-xs">
                {savingConfig ? "Saving..." : "Save Daily Rules"}
              </button>
              <button type="button" onClick={() => setConfigOpen(false)} className="eco-btn-secondary text-xs">
                Close
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Search & Multi-Faceted Filtering */}
      <form onSubmit={handleApplyFilters} className="eco-card p-5 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-forest">
            <Filter className="h-3.5 w-3.5" />
            Search &amp; Filter Students
          </span>
          <div className="flex items-center gap-2">
            <button type="button" onClick={handleResetFilters} className="text-xs font-semibold text-sage-muted hover:text-ink">
              Reset Filters
            </button>
            <button type="submit" className="eco-btn-primary text-xs py-1.5 px-3.5">
              Apply Filters
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="relative">
            <Search className="h-4 w-4 text-sage-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters((p) => ({ ...p, search: e.target.value }))}
              placeholder="Name, Register No, Email..."
              className="eco-input pl-9"
            />
          </div>

          <select
            value={filters.department}
            onChange={(e) => setFilters((p) => ({ ...p, department: e.target.value }))}
            className="eco-input"
            aria-label="Filter by department"
          >
            {departments.map((d) => (
              <option key={d} value={d}>
                {d === "All" ? "All Departments" : d}
              </option>
            ))}
          </select>

          <select
            value={filters.activity_slug}
            onChange={(e) => setFilters((p) => ({ ...p, activity_slug: e.target.value }))}
            className="eco-input"
            aria-label="Filter by activity"
          >
            <option value="All">All Eco-Activities</option>
            {activitiesList.map((a) => (
              <option key={a.slug} value={a.slug}>
                {a.activity_name}
              </option>
            ))}
          </select>

          <select
            value={filters.submission_status}
            onChange={(e) => setFilters((p) => ({ ...p, submission_status: e.target.value }))}
            className="eco-input"
            aria-label="Filter by submission status"
          >
            <option value="All">All Submission Statuses</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
            <option value="Failed Verification">Failed Verification</option>
            <option value="Pending Retry">Pending Retry</option>
          </select>

          <select
            value={filters.quiz_status}
            onChange={(e) => setFilters((p) => ({ ...p, quiz_status: e.target.value }))}
            className="eco-input"
            aria-label="Filter by quiz completion"
          >
            <option value="All">All Quiz Participation</option>
            <option value="completed">Has Completed Quizzes</option>
            <option value="none">No Quizzes Completed</option>
          </select>

          <select
            value={filters.streak_filter}
            onChange={(e) => setFilters((p) => ({ ...p, streak_filter: e.target.value }))}
            className="eco-input"
            aria-label="Filter by streak"
          >
            <option value="All">All Streaks</option>
            <option value="active">Active Streak (1+ Days)</option>
            <option value="streak_7">7+ Day Streak Achieved</option>
            <option value="streak_30">30+ Day Streak Achieved</option>
            <option value="zero">0 Day Current Streak</option>
          </select>

          <select
            value={filters.badge_slug}
            onChange={(e) => setFilters((p) => ({ ...p, badge_slug: e.target.value }))}
            className="eco-input"
            aria-label="Filter by badge"
          >
            <option value="All">All Achievement Badges</option>
            {badgesList.map((b) => (
              <option key={b.slug} value={b.slug}>
                {b.badge_name}
              </option>
            ))}
          </select>

          <div className="grid grid-cols-2 gap-2">
            <input
              type="date"
              value={filters.date_from}
              onChange={(e) => setFilters((p) => ({ ...p, date_from: e.target.value }))}
              className="eco-input text-xs"
              title="Date From"
            />
            <input
              type="date"
              value={filters.date_to}
              onChange={(e) => setFilters((p) => ({ ...p, date_to: e.target.value }))}
              className="eco-input text-xs"
              title="Date To"
            />
          </div>
        </div>
      </form>

      {/* Students Overview Table */}
      {loading ? (
        <LoadingSpinner label="Loading student progress overview..." />
      ) : (
        <div className="eco-card overflow-hidden">
          <div className="max-h-[420px] overflow-y-auto overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead className="sticky top-0 z-10 bg-sage/95 backdrop-blur-sm">
                <tr className="border-b border-sage-border bg-sage/40 text-xs font-bold uppercase tracking-wide text-sage-muted">
                  <th className="py-3.5 px-4">Student</th>
                  <th className="py-3.5 px-4">Dept / Year</th>
                  <th className="py-3.5 px-4 text-right">Points</th>
                  <th className="py-3.5 px-4 text-right">Streak</th>
                  <th className="py-3.5 px-4 text-right">Eco / Quizzes</th>
                  <th className="py-3.5 px-4 text-right">Badges</th>
                  <th className="py-3.5 px-4 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-sage-border">
                {students.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="py-10 text-center text-sage-muted">
                      No students match the selected filters.
                    </td>
                  </tr>
                ) : (
                  students.map((st) => {
                    const isSelected = selectedStudentId === st.id;
                    return (
                      <tr
                        key={st.id}
                        className={`hover:bg-cream/70 ${isSelected ? "bg-sage/35" : ""}`}
                      >
                        <td className="py-3.5 px-4">
                          <div className="flex items-center gap-3">
                            <Avatar name={st.full_name} src={st.avatar_url} size="sm" />
                            <div className="min-w-0">
                              <p className="font-semibold text-ink truncate">{st.full_name}</p>
                              <p className="text-xs text-sage-muted truncate">
                                {st.student_id} · {st.email}
                              </p>
                            </div>
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-xs text-sage-muted">
                          {st.department_or_class} · {st.year_or_class}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <p className="font-bold text-forest">{st.total_points} pts</p>
                          <p className="text-[11px] text-sage-muted">
                            {st.eco_points} eco · {st.quiz_points} quiz
                          </p>
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <p className="font-bold text-ink">{st.current_streak}d active</p>
                          <p className="text-[11px] text-sage-muted">Best {st.longest_streak}d</p>
                        </td>
                        <td className="py-3.5 px-4 text-right text-xs text-ink">
                          {st.approved_submissions}/{st.total_submissions} eco · {st.completed_quizzes} quiz
                        </td>
                        <td className="py-3.5 px-4 text-right font-bold text-forest">
                          {st.badges_earned}
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <button
                            type="button"
                            onClick={() => {
                              setActiveTab("overview");
                              loadStudentDetail(st.id);
                            }}
                            className="eco-btn-primary text-xs py-1.5 px-3"
                          >
                            Monitor
                          </button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Selected Student 7-Tab Detailed Inspector */}
      {selectedStudentId && (
        <div className="eco-card p-6 space-y-6 border-2 border-forest/30">
          {detailLoading || !detail ? (
            <LoadingSpinner label="Loading complete student history..." />
          ) : (
            <>
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-sage-border pb-4">
                <div className="flex items-center gap-3.5">
                  <Avatar name={detail.overview.full_name} src={detail.overview.avatar_url} size="md" />
                  <div>
                    <h2 className="font-display text-xl font-bold text-ink">
                      {detail.overview.full_name}
                    </h2>
                    <p className="text-xs text-sage-muted">
                      {detail.overview.student_id} · {detail.overview.email} · {detail.overview.department_or_class} ({detail.overview.year_or_class})
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-sage px-3 py-1 text-xs font-bold text-forest">
                    {detail.overview.total_points} pts · {detail.overview.current_streak}d Streak
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedStudentId(null);
                      setDetail(null);
                    }}
                    className="eco-btn-secondary text-xs py-1.5 px-3"
                  >
                    Close
                  </button>
                </div>
              </div>

              {/* 7 Separate Monitoring Tabs */}
              <div className="flex flex-wrap gap-2 border-b border-sage-border pb-3">
                {DETAIL_TABS.map(({ id, label, icon: Icon }) => (
                  <button
                    key={id}
                    type="button"
                    onClick={() => setActiveTab(id)}
                    className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold border transition-colors ${
                      activeTab === id
                        ? "bg-forest text-white border-forest"
                        : "bg-white text-ink border-sage-border hover:bg-sage"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{label}</span>
                  </button>
                ))}
              </div>

              {/* Tab 1: Overview */}
              {activeTab === "overview" && (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
                  <div className="rounded-xl bg-cream p-4 border border-sage-border space-y-1">
                    <p className="text-xs text-sage-muted">Register Number</p>
                    <p className="font-mono font-bold text-ink">{detail.overview.student_id}</p>
                    <p className="text-xs text-sage-muted pt-1">Account Status</p>
                    <p className="font-semibold text-forest capitalize">{detail.overview.account_status}</p>
                  </div>
                  <div className="rounded-xl bg-cream p-4 border border-sage-border space-y-1">
                    <p className="text-xs text-sage-muted">College &amp; Cohort</p>
                    <p className="font-bold text-ink">{detail.overview.college_name}</p>
                    <p className="text-xs text-sage-muted">
                      {detail.overview.department_or_class} · {detail.overview.year_or_class}
                    </p>
                  </div>
                  <div className="rounded-xl bg-sage/45 p-4 border border-sage-border space-y-1">
                    <p className="text-xs text-forest font-semibold">Total Points &amp; Badges</p>
                    <p className="font-display text-2xl font-extrabold text-forest">
                      {detail.overview.total_points} pts
                    </p>
                    <p className="text-xs text-ink">
                      {detail.overview.badges_earned} badges · {detail.overview.approved_submissions} eco · {detail.overview.completed_quizzes} quizzes
                    </p>
                  </div>
                  <div className="rounded-xl bg-cream p-4 border border-sage-border space-y-1">
                    <p className="text-xs text-sage-muted">Green Streak Record</p>
                    <p className="font-display text-2xl font-extrabold text-ink">
                      {detail.overview.current_streak} Days
                    </p>
                    <p className="text-xs text-sage-muted">
                      Longest: {detail.overview.longest_streak}d · Qualifying Days: {detail.overview.total_qualifying_days}
                    </p>
                  </div>
                </div>
              )}

              {/* Tab 2: Environmental Activities */}
              {activeTab === "activities" && (
                <div className="space-y-5">
                  {detail.activities.length === 0 ? (
                    <p className="text-sm text-sage-muted py-6 text-center">
                      No environmental activity submissions recorded for this student.
                    </p>
                  ) : (
                    detail.activities.map((sub) => (
                      <div key={sub.id} className="rounded-2xl border border-sage-border bg-cream/60 p-5 space-y-4">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex items-center gap-2">
                              <h3 className="font-display font-bold text-ink text-base">
                                {sub.activity_name}
                              </h3>
                              <span className="rounded-full bg-white border border-sage-border px-2.5 py-0.5 text-[11px] font-semibold text-forest capitalize">
                                {sub.activity_category || sub.activity_type}
                              </span>
                            </div>
                            <p className="text-xs text-sage-muted mt-0.5">
                              Submitted {new Date(sub.created_at).toLocaleString()} · {sub.description}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <StatusBadge status={sub.verification_status} />
                            <span className="text-xs font-bold text-forest">+{sub.points_awarded} pts</span>
                          </div>
                        </div>

                        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                          <div>
                            <p className="text-[11px] font-bold uppercase text-sage-muted mb-1">Original Before</p>
                            <SubmissionPhoto
                              src={sub.before_image_url}
                              alt="Original before"
                              zoomable={true}
                              className="h-40 w-full rounded-xl object-cover border border-sage-border bg-white"
                            />
                          </div>
                          <div>
                            <p className="text-[11px] font-bold uppercase text-sage-muted mb-1">Original After</p>
                            <SubmissionPhoto
                              src={sub.after_image_url}
                              alt="Original after"
                              zoomable={true}
                              className="h-40 w-full rounded-xl object-cover border border-sage-border bg-white"
                            />
                          </div>
                          <div>
                            <p className="text-[11px] font-bold uppercase text-forest mb-1">YOLO Before</p>
                            {sub.before_annotated_image_url ? (
                              <SubmissionPhoto
                                src={sub.before_annotated_image_url}
                                alt="YOLO annotated before"
                                zoomable={true}
                                className="h-40 w-full rounded-xl object-cover border border-forest/30 bg-white"
                              />
                            ) : (
                              <div className="h-40 rounded-xl border border-sage-border bg-white flex items-center justify-center text-xs text-sage-muted">
                                Not generated
                              </div>
                            )}
                          </div>
                          <div>
                            <p className="text-[11px] font-bold uppercase text-forest mb-1">YOLO After</p>
                            {sub.after_annotated_image_url ? (
                              <SubmissionPhoto
                                src={sub.after_annotated_image_url}
                                alt="YOLO annotated after"
                                zoomable={true}
                                className="h-40 w-full rounded-xl object-cover border border-forest/30 bg-white"
                              />
                            ) : (
                              <div className="h-40 rounded-xl border border-sage-border bg-white flex items-center justify-center text-xs text-sage-muted">
                                Not generated
                              </div>
                            )}
                          </div>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs bg-white rounded-xl p-3.5 border border-sage-border">
                          <div>
                            <p className="font-semibold text-sage-muted">Before GPS &amp; Accuracy</p>
                            <p className="font-mono text-ink mt-0.5">
                              {formatCoords(sub.before_latitude, sub.before_longitude)} (±{sub.before_accuracy ?? "?"} m)
                            </p>
                            <p className="text-sage-muted">Campus Dist: {sub.college_distance_before ?? "-"} m</p>
                          </div>
                          <div>
                            <p className="font-semibold text-sage-muted">After GPS &amp; Accuracy</p>
                            <p className="font-mono text-ink mt-0.5">
                              {formatCoords(sub.after_latitude, sub.after_longitude)} (±{sub.after_accuracy ?? "?"} m)
                            </p>
                            <p className="text-sage-muted">Campus Dist: {sub.college_distance_after ?? "-"} m</p>
                          </div>
                          <div>
                            <p className="font-semibold text-sage-muted">Geofence &amp; Pair Distance</p>
                            <p className="font-bold text-ink mt-0.5">{sub.gps_verification_status}</p>
                            <p className="text-sage-muted">Before ↔ After Gap: {sub.distance_between_captures ?? "-"} m</p>
                          </div>
                        </div>

                        {sub.college_snapshot && (
                          <details className="rounded-xl bg-white border border-sage-border p-3">
                            <summary className="cursor-pointer text-xs font-semibold text-forest inline-flex items-center gap-1.5">
                              <MapPin className="h-3.5 w-3.5" />
                              Inspect GPS Location Map
                            </summary>
                            <div className="mt-3">
                              <CollegeMap
                                collegeLat={sub.college_snapshot.latitude}
                                collegeLng={sub.college_snapshot.longitude}
                                collegeName={sub.college_snapshot.college_name}
                                radiusMeters={sub.college_snapshot.allowed_radius_meters}
                                beforePoint={{
                                  latitude: sub.before_latitude,
                                  longitude: sub.before_longitude,
                                  distance: sub.college_distance_before,
                                }}
                                afterPoint={{
                                  latitude: sub.after_latitude,
                                  longitude: sub.after_longitude,
                                  distance: sub.college_distance_after,
                                }}
                                heightClass="h-48"
                              />
                            </div>
                          </details>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Tab 3: AI Verification & YOLO Details */}
              {activeTab === "ai" && (
                <div className="space-y-5">
                  {detail.activities.length === 0 ? (
                    <p className="text-sm text-sage-muted py-6 text-center">
                      No AI verification records found for this student.
                    </p>
                  ) : (
                    detail.activities.map((sub) => (
                      <div key={sub.id} className="rounded-2xl border border-sage-border bg-white p-5 space-y-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <h3 className="font-display font-bold text-ink">
                              {sub.activity_name} — {new Date(sub.created_at).toLocaleString()}
                            </h3>
                            <p className="text-xs text-sage-muted">
                              AI Model: {sub.ai_model || "N/A"} · YOLO Model: {sub.yolo_model || "N/A"}
                            </p>
                          </div>
                          <StatusBadge status={sub.verification_status} />
                        </div>
                        <VerificationBreakdown submission={sub} />
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Tab 4: Daily Quizzes */}
              {activeTab === "quizzes" && (
                <div className="overflow-x-auto">
                  {detail.quizzes.length === 0 ? (
                    <p className="text-sm text-sage-muted py-6 text-center">
                      No quiz attempts recorded for this student.
                    </p>
                  ) : (
                    <table className="w-full text-left text-sm">
                      <thead className="bg-cream text-xs text-sage-muted border-b border-sage-border">
                        <tr>
                          <th className="py-2.5 px-3 font-semibold">Day &amp; Topic</th>
                          <th className="py-2.5 px-3 font-semibold">Attempted</th>
                          <th className="py-2.5 px-3 font-semibold text-right">Q Count</th>
                          <th className="py-2.5 px-3 font-semibold text-right">Correct / Wrong</th>
                          <th className="py-2.5 px-3 font-semibold text-right">Score</th>
                          <th className="py-2.5 px-3 font-semibold text-right">Points</th>
                          <th className="py-2.5 px-3 font-semibold">Version / Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-sage-border">
                        {detail.quizzes.map((q) => (
                          <tr key={q.attempt_id}>
                            <td className="py-3 px-3">
                              <span className="font-bold text-forest mr-1.5">Day {q.day_number}</span>
                              <span className="text-ink">{q.topic}</span>
                            </td>
                            <td className="py-3 px-3 text-xs text-sage-muted">
                              {new Date(q.submitted_at || q.started_at).toLocaleString()}
                            </td>
                            <td className="py-3 px-3 text-right">{q.total_questions}</td>
                            <td className="py-3 px-3 text-right text-xs">
                              <span className="text-forest font-semibold">{q.correct_answers}</span> /{" "}
                              <span className="text-red-700 font-semibold">{q.incorrect_answers}</span>
                            </td>
                            <td className="py-3 px-3 text-right font-semibold">
                              {q.final_score}/{q.total_questions} ({q.accuracy_percent}%)
                            </td>
                            <td className="py-3 px-3 text-right font-bold text-forest">
                              +{q.earned_points} pts
                            </td>
                            <td className="py-3 px-3 text-xs">
                              v{q.document_version} · <span className="capitalize">{q.completion_status}</span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              )}

              {/* Tab 5: Points History */}
              {activeTab === "points" && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="rounded-xl bg-sage/45 p-3.5 border border-sage-border">
                      <p className="text-[11px] font-semibold text-forest">Total Student Points</p>
                      <p className="text-xl font-extrabold text-forest">{detail.points.total_points} pts</p>
                    </div>
                    <div className="rounded-xl bg-cream p-3.5 border border-sage-border">
                      <p className="text-[11px] font-semibold text-sage-muted">Eco-Activity Rewards</p>
                      <p className="text-xl font-extrabold text-ink">{detail.points.eco_activity_points} pts</p>
                    </div>
                    <div className="rounded-xl bg-cream p-3.5 border border-sage-border">
                      <p className="text-[11px] font-semibold text-sage-muted">Quiz Rewards</p>
                      <p className="text-xl font-extrabold text-ink">{detail.points.quiz_points} pts</p>
                    </div>
                    <div className="rounded-xl bg-cream p-3.5 border border-sage-border">
                      <p className="text-[11px] font-semibold text-sage-muted">Transactions</p>
                      <p className="text-xl font-extrabold text-ink">{detail.points.transactions.length}</p>
                    </div>
                  </div>

                  {detail.points.transactions.length === 0 ? (
                    <p className="text-sm text-sage-muted py-4 text-center">
                      No point transactions recorded yet.
                    </p>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-sm">
                        <thead className="bg-cream text-xs text-sage-muted border-b border-sage-border">
                          <tr>
                            <th className="py-2.5 px-3 font-semibold">Date</th>
                            <th className="py-2.5 px-3 font-semibold">Type</th>
                            <th className="py-2.5 px-3 font-semibold">Reason</th>
                            <th className="py-2.5 px-3 font-semibold text-right">Points</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-sage-border">
                          {detail.points.transactions.map((tx) => (
                            <tr key={tx.id}>
                              <td className="py-2.5 px-3 text-xs text-sage-muted">
                                {tx.created_at ? new Date(tx.created_at).toLocaleString() : "—"}
                              </td>
                              <td className="py-2.5 px-3 text-xs font-semibold text-ink uppercase">
                                {tx.transaction_type.replace("_", " ")}
                              </td>
                              <td className="py-2.5 px-3 text-sm text-ink">{tx.reason}</td>
                              <td className="py-2.5 px-3 text-right font-bold text-forest">
                                +{tx.points} pts
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}

              {/* Tab 6: Streak Calendar & Daily Completion Log */}
              {activeTab === "streak" && (
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  <div className="lg:col-span-6 space-y-4">
                    <div className="grid grid-cols-3 gap-3 text-center">
                      <div className="rounded-xl bg-sage/45 p-3 border border-sage-border">
                        <p className="text-[11px] font-semibold text-forest">Current</p>
                        <p className="text-xl font-extrabold text-forest">{detail.streaks.summary.current_streak}d</p>
                      </div>
                      <div className="rounded-xl bg-cream p-3 border border-sage-border">
                        <p className="text-[11px] font-semibold text-sage-muted">Longest</p>
                        <p className="text-xl font-extrabold text-ink">{detail.streaks.summary.longest_streak}d</p>
                      </div>
                      <div className="rounded-xl bg-cream p-3 border border-sage-border">
                        <p className="text-[11px] font-semibold text-sage-muted">Missed Days</p>
                        <p className="text-xl font-extrabold text-rose-700">{detail.streaks.missed_days.length}</p>
                      </div>
                    </div>

                    <StreakCalendar
                      calendarData={detail.streaks.calendar}
                      onMonthChange={(nextMonth) => loadStudentDetail(selectedStudentId, nextMonth)}
                      loading={detailLoading}
                    />

                    {detail.streaks.streak_reset_dates.length > 0 && (
                      <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-rose-800">
                        <strong>Streak Reset Dates:</strong>{" "}
                        {detail.streaks.streak_reset_dates.join(", ")}
                      </div>
                    )}
                  </div>

                  <div className="lg:col-span-6 space-y-3">
                    <h3 className="font-display font-bold text-ink text-sm flex items-center gap-1.5">
                      <CalendarDays className="h-4 w-4 text-forest" />
                      Daily Completion History ({detail.streaks.daily_completions.length} days tracked)
                    </h3>
                    <div className="max-h-96 overflow-y-auto rounded-xl border border-sage-border divide-y divide-sage-border">
                      {detail.streaks.daily_completions.length === 0 ? (
                        <p className="p-4 text-xs text-sage-muted text-center">
                          No daily completion records yet.
                        </p>
                      ) : (
                        detail.streaks.daily_completions.map((dc) => (
                          <div key={dc.completion_date} className="px-3.5 py-2.5 flex items-center justify-between gap-3 text-xs">
                            <div>
                              <p className="font-bold text-ink">{dc.completion_date}</p>
                              <p className="text-sage-muted">
                                Eco: {dc.eco_approved_count} · Quiz: {dc.quiz_completed_count} · Streak: {dc.streak_value}d
                              </p>
                            </div>
                            <span
                              className={`rounded-full px-2.5 py-0.5 font-semibold capitalize ${
                                dc.qualifying_day
                                  ? "bg-emerald-50 text-forest border border-emerald-200"
                                  : dc.daily_completion_status === "partial" || dc.daily_completion_status === "pending"
                                  ? "bg-amber-50 text-amber-800 border border-amber-200"
                                  : "bg-rose-50 text-rose-700 border border-rose-200"
                              }`}
                            >
                              {dc.daily_completion_status}
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Tab 7: Achievement Badges */}
              {activeTab === "badges" && (
                <div className="space-y-5">
                  <div className="space-y-3">
                    <h3 className="font-display font-bold text-ink text-sm flex items-center gap-1.5">
                      <Sparkles className="h-4 w-4 text-forest" />
                      Earned Badges ({detail.badges.earned_badges.length})
                    </h3>
                    {detail.badges.earned_badges.length === 0 ? (
                      <p className="text-xs text-sage-muted">No badges unlocked yet.</p>
                    ) : (
                      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                        {detail.badges.earned_badges.map((b) => (
                          <div key={b.id} className="rounded-xl border border-forest/35 bg-emerald-50/40 p-4 flex flex-col items-center text-center gap-2">
                            <img src={b.image_url} alt={b.badge_name} className="h-20 w-20 object-contain" />
                            <p className="font-bold text-ink text-sm">{b.badge_name}</p>
                            <p className="text-[11px] text-sage-muted">{b.description}</p>
                            <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-forest">
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              {b.awarded_at ? new Date(b.awarded_at).toLocaleDateString() : "Earned"}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="space-y-3">
                    <h3 className="font-display font-bold text-ink text-sm flex items-center gap-1.5">
                      <Lock className="h-4 w-4 text-sage-muted" />
                      Locked Badges ({detail.badges.locked_badges.length})
                    </h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                      {detail.badges.locked_badges.map((b) => (
                        <div key={b.id} className="rounded-xl border border-sage-border bg-cream/60 p-4 flex flex-col items-center text-center gap-2">
                          <img src={b.image_url} alt={b.badge_name} className="h-20 w-20 object-contain" />
                          <p className="font-bold text-ink text-sm">{b.badge_name}</p>
                          <div className="w-full">
                            <ProgressBar value={b.progress_percent} label="Progress" rightLabel={b.progress_label} />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
