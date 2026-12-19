import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Award,
  CheckCircle2,
  ClipboardList,
  Crosshair,
  Eye,
  MapPin,
  Sprout,
  Trash2,
  Users,
  X,
  XCircle,
} from "lucide-react";
import Avatar from "../components/common/Avatar";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import VerificationBreakdown from "../components/common/VerificationBreakdown";
import CollegeMap from "../components/maps/CollegeMap";
import { useAuth } from "../context/AuthContext";
import { collegeApi, extractErrorMessage } from "../services/api";
import {
  formatCoords,
  getBestEffortCurrentPosition,
  reverseGeocodeCoords,
} from "../utils/geo";

export default function CollegeDashboard() {
  const { refreshProfile } = useAuth();
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [updatingGps, setUpdatingGps] = useState(false);
  const [gpsError, setGpsError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await collegeApi.getDashboard();
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Unable to load college dashboard."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
  }, []);

  const handleRemoveSubmission = async (sub) => {
    const ptsNote =
      sub.points_awarded > 0
        ? ` This will also deduct ${sub.points_awarded} pts from ${sub.student_name}.`
        : "";
    if (!window.confirm(`Remove ${sub.student_name}'s "${sub.activity_name}" submission?${ptsNote}`)) {
      return;
    }
    setDeletingId(sub.id);
    setError("");
    setNotice("");
    try {
      const res = await collegeApi.deleteSubmission(sub.id);
      if (selected?.id === sub.id) setSelected(null);
      setNotice(
        `Removed "${sub.activity_name}" for ${sub.student_name}${
          res.points_revoked > 0 ? ` (-${res.points_revoked} pts deducted)` : ""
        }.`
      );
      await loadDashboard();
    } catch (err) {
      setError(extractErrorMessage(err, "Could not remove student activity."));
    } finally {
      setDeletingId(null);
    }
  };

  const handleUpdateCurrentGps = async () => {
    if (!data?.college) return;
    setUpdatingGps(true);
    setGpsError("");
    setNotice("");
    try {
      const pos = await getBestEffortCurrentPosition();
      const nextLat = Number(pos.latitude.toFixed(6));
      const nextLng = Number(pos.longitude.toFixed(6));
      const resolved = await reverseGeocodeCoords(nextLat, nextLng);

      const safeRadius = Math.min(
        5000,
        Math.max(50, Number(data.college.allowed_radius_meters) || 300)
      );
      const safeAccuracy = Math.min(
        1000,
        Math.max(20, Number(data.college.max_gps_accuracy_meters) || 300)
      );

      const updated = await collegeApi.updateLocation({
        latitude: nextLat,
        longitude: nextLng,
        allowed_radius_meters: safeRadius,
        max_gps_accuracy_meters: safeAccuracy,
        address:
          resolved?.address && resolved.address.length >= 3
            ? resolved.address
            : undefined,
        city: resolved?.city && resolved.city.length >= 2 ? resolved.city : undefined,
        state: resolved?.state && resolved.state.length >= 2 ? resolved.state : undefined,
      });

      await refreshProfile();
      await loadDashboard();
      const accuracyText =
        pos.accuracy != null ? ` (±${Math.round(pos.accuracy)} m accuracy)` : "";
      setNotice(
        `Campus location updated to your current GPS (${updated.latitude.toFixed(
          5
        )}, ${updated.longitude.toFixed(5)})${accuracyText} — ${updated.address}, ${updated.city}.`
      );
    } catch (err) {
      setGpsError(
        err?.response
          ? extractErrorMessage(err, "Could not save your current GPS location.")
          : err?.message || "Could not read your current GPS location."
      );
    } finally {
      setUpdatingGps(false);
    }
  };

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
            <p className="text-sm text-emerald-50/90 mt-1 flex flex-wrap items-center gap-1.5">
              <MapPin className="h-4 w-4 shrink-0" />
              <span>
                {college.address}, {college.city}, {college.state} · GPS:{" "}
                <span className="font-mono">{formatCoords(college.latitude, college.longitude)}</span> ·
                Geofence Radius: {Math.round(college.allowed_radius_meters)} m
              </span>
            </p>
          </div>
          <div className="flex flex-wrap gap-3 shrink-0">
            <button
              type="button"
              disabled={updatingGps}
              onClick={handleUpdateCurrentGps}
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-forest hover:bg-emerald-50 transition-colors disabled:opacity-60"
            >
              <Crosshair className="h-4 w-4" />
              {updatingGps ? "Updating GPS..." : "Use My Current GPS"}
            </button>
            <Link
              to="/college/monitoring"
              className="inline-flex items-center gap-2 rounded-xl bg-white/15 border border-white/30 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/25 transition-colors"
            >
              <Eye className="h-4 w-4" />
              Monitor Students
            </Link>
            <Link
              to="/college/students"
              className="inline-flex items-center gap-2 rounded-xl bg-white/15 border border-white/30 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/25 transition-colors"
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

      {gpsError && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-red-700 border-red-200 bg-red-50 text-sm">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{gpsError}</span>
        </div>
      )}

      {notice && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-forest border-emerald-200 bg-emerald-50 text-sm">
          <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{notice}</span>
        </div>
      )}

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
            <div className="space-y-3 max-h-[340px] overflow-y-auto pr-1">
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
                  <div className="flex items-center gap-2 shrink-0">
                    <StatusBadge status={sub.verification_status} />
                    <span className="text-xs font-bold text-forest">+{sub.points_awarded} pts</span>
                    <button
                      type="button"
                      onClick={() => setSelected(sub)}
                      className="rounded-lg p-1.5 text-forest hover:bg-sage"
                      title="View activity details"
                    >
                      <Eye className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      disabled={deletingId === sub.id}
                      onClick={() => handleRemoveSubmission(sub)}
                      className="rounded-lg p-1.5 text-red-700 hover:bg-red-50 disabled:opacity-50"
                      title="Remove activity"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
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
            <div className="space-y-3 max-h-[340px] overflow-y-auto pr-1">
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
                  {selected.student_name} — {selected.activity_name}
                </h2>
                <p className="text-xs text-sage-muted mt-0.5">
                  Submitted {new Date(selected.created_at).toLocaleString()}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={selected.verification_status} />
                <button
                  type="button"
                  disabled={deletingId === selected.id}
                  onClick={() => handleRemoveSubmission(selected)}
                  className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-100"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Remove
                </button>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="rounded-lg p-1.5 text-sage-muted hover:bg-sage"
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
                  GPS: {formatCoords(selected.before_latitude, selected.before_longitude)} · Dist:{" "}
                  {selected.college_distance_before} m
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
                  GPS: {formatCoords(selected.after_latitude, selected.after_longitude)} · Dist:{" "}
                  {selected.college_distance_after} m
                </p>
              </div>
            </div>

            {selected.college_snapshot && (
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
            )}

            <VerificationBreakdown submission={selected} />
          </div>
        </div>
      )}
    </div>
  );
}
