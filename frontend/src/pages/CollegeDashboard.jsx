import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Award,
  CheckCircle2,
  ClipboardList,
  MapPin,
  Sprout,
  Users,
  XCircle,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import { collegeApi, extractErrorMessage } from "../services/api";

export default function CollegeDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const res = await collegeApi.getDashboard();
        if (active) setData(res);
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Unable to load college dashboard."));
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
    return <LoadingSpinner label="Loading college sustainability overview..." />;
  }

  if (error) {
    return (
      <div className="eco-card p-6 flex items-start gap-3 text-red-700 border-red-200 bg-red-50">
        <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
        <p className="text-sm">{error}</p>
      </div>
    );
  }

  const { college, stats, top_students, recent_submissions } = data;

  const cards = [
    { label: "Registered Students", value: stats.total_students, icon: Users, tone: "bg-sage text-forest" },
    { label: "Activities Submitted", value: stats.total_submissions, icon: ClipboardList, tone: "bg-emerald-50 text-forest" },
    { label: "Auto-Approved", value: stats.approved_submissions, icon: CheckCircle2, tone: "bg-emerald-50 text-forest" },
    { label: "Rejected / Failed GPS", value: stats.rejected_submissions, icon: XCircle, tone: "bg-rose-50 text-rose-700" },
    { label: "Total Campus Points", value: stats.total_points_earned, icon: Sprout, tone: "bg-amber-50 text-amber-700" },
  ];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <section className="relative overflow-hidden rounded-2xl border border-sage-border bg-forest-dark text-white shadow-card">
        <img
          src="/images/banner-forest.png"
          alt="Campus canopy"
          className="absolute inset-0 h-full w-full object-cover opacity-25"
        />
        <div className="relative z-10 p-6 sm:p-8 flex flex-col md:flex-row md:items-center justify-between gap-5">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-emerald-100">
              {college.college_code} · Automated Monitoring Portal
            </p>
            <h1 className="font-display text-2xl sm:text-3xl font-bold mt-1">
              {college.college_name}
            </h1>
            <p className="text-sm text-emerald-50/90 mt-1 flex items-center gap-1.5">
              <MapPin className="h-4 w-4 shrink-0" />
              {college.address}, {college.city}, {college.state} · Geofence Radius: {Math.round(college.allowed_radius_meters)} m
            </p>
          </div>
          <div className="flex flex-wrap gap-3 shrink-0">
            <Link
              to="/college/students"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-forest hover:bg-emerald-50 transition-colors"
            >
              <Users className="h-4 w-4" />
              Manage Students
            </Link>
            <Link
              to="/college/location"
              className="inline-flex items-center gap-2 rounded-xl bg-white/15 border border-white/30 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/25 transition-colors"
            >
              <MapPin className="h-4 w-4" />
              Campus Geofence
            </Link>
          </div>
        </div>
      </section>

      {/* Stat Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {cards.map(({ label, value, icon: Icon, tone }) => (
          <div key={label} className="eco-card p-4 flex items-start justify-between">
            <div>
              <p className="text-xs font-medium text-sage-muted">{label}</p>
              <p className="font-display text-2xl font-bold text-ink mt-1">{value}</p>
            </div>
            <div className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 ${tone}`}>
              <Icon className="h-4.5 w-4.5" />
            </div>
          </div>
        ))}
      </section>

      {/* Top Students & Recent Submissions */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="eco-card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-lg font-bold text-ink">
                Recent Student Submissions
              </h2>
              <p className="text-xs text-sage-muted">
                Read-only monitoring of GPS &amp; Groq Qwen AI evaluations (no manual approval required).
              </p>
            </div>
            <Link to="/college/activities" className="text-xs font-semibold text-forest hover:underline">
              View All →
            </Link>
          </div>

          {recent_submissions.length === 0 ? (
            <div className="rounded-xl border border-dashed border-sage-border bg-cream/60 p-8 text-center text-sm text-sage-muted">
              No student submissions recorded for your college yet.
            </div>
          ) : (
            <div className="space-y-3">
              {recent_submissions.map((sub) => (
                <div
                  key={sub.id}
                  className="rounded-xl border border-sage-border p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="flex -space-x-2 shrink-0">
                      <SubmissionPhoto
                        src={sub.before_image_url}
                        alt="Before"
                        className="h-11 w-11 rounded-lg object-cover border-2 border-white"
                      />
                      <SubmissionPhoto
                        src={sub.after_image_url}
                        alt="After"
                        className="h-11 w-11 rounded-lg object-cover border-2 border-white"
                      />
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink truncate">
                        {sub.student_name} · {sub.activity_name}
                      </p>
                      <p className="text-xs text-sage-muted truncate">
                        Campus Dist: {sub.college_distance_after ?? "-"} m
                        {sub.cleanliness_improvement_score != null &&
                          ` · AI Score: ${sub.cleanliness_improvement_score}/100`}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5 shrink-0">
                    <StatusBadge status={sub.verification_status} />
                    <span className="text-xs font-bold text-forest">+{sub.points_awarded} pts</span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="eco-card p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-bold text-ink flex items-center gap-1.5">
              <Award className="h-4.5 w-4.5 text-forest" />
              Leaderboard (High Points)
            </h2>
            <Link to="/college/leaderboard" className="text-xs font-semibold text-forest hover:underline">
              Full List →
            </Link>
          </div>

          {top_students.length === 0 ? (
            <p className="text-sm text-sage-muted">No students ranked yet.</p>
          ) : (
            <div className="space-y-3">
              {top_students.map((st) => (
                <div
                  key={st.student_record_id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-sage-border p-3"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <span className="text-xs font-bold text-forest w-5">#{st.rank}</span>
                    <Avatar name={st.full_name} src={st.avatar_url} size="sm" />
                    <div className="min-w-0">
                      <p className="text-sm font-semibold text-ink truncate">{st.full_name}</p>
                      <p className="text-[11px] text-sage-muted truncate">
                        {st.department_or_class}
                      </p>
                    </div>
                  </div>
                  <span className="text-xs font-bold text-forest shrink-0">
                    {st.total_points} pts
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
