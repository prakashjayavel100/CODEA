import { useEffect, useState } from "react";
import { AlertCircle, BarChart3, ClipboardList, Eye, MapPin, X } from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import CollegeMap from "../components/maps/CollegeMap";
import { collegeApi, extractErrorMessage, resolveAssetUrl } from "../services/api";
import { formatCoords } from "../utils/geo";

const STATUS_FILTERS = ["All", "Approved", "Rejected", "Failed Verification", "Pending Retry"];

export default function CollegeSubmissions({ mode = "activities" }) {
  const [submissions, setSubmissions] = useState([]);
  const [statusFilter, setStatusFilter] = useState("All");
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const params = statusFilter !== "All" ? { status: statusFilter } : {};
        const res = await collegeApi.listSubmissions(params);
        if (active) setSubmissions(res);
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Could not load college submissions."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [statusFilter]);

  const approvedCount = submissions.filter((s) => s.verification_status === "Approved").length;
  const avgScoreItems = submissions.filter((s) => s.cleanliness_improvement_score != null);
  const avgScore =
    avgScoreItems.length > 0
      ? Math.round(
          avgScoreItems.reduce((sum, s) => sum + Number(s.cleanliness_improvement_score), 0) /
            avgScoreItems.length
        )
      : null;

  return (
    <div className="space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          {mode === "results" ? <BarChart3 className="h-3.5 w-3.5" /> : <ClipboardList className="h-3.5 w-3.5" />}
          Automated Verification Monitoring
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          {mode === "results" ? "Activity Results & AI Scores" : "All Student Activities"}
        </h1>
        <p className="text-sm text-sage-muted mt-1">
          Monitor every Before/After capture, GPS distance from campus, and Groq Qwen AI grade across your college. Approval and point awards are handled automatically by the backend.
        </p>
      </div>

      {mode === "results" && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="eco-card p-4">
            <p className="text-xs text-sage-muted">Submissions Listed</p>
            <p className="font-display text-2xl font-bold text-ink mt-1">{submissions.length}</p>
          </div>
          <div className="eco-card p-4">
            <p className="text-xs text-sage-muted">Automatically Approved</p>
            <p className="font-display text-2xl font-bold text-forest mt-1">{approvedCount}</p>
          </div>
          <div className="eco-card p-4">
            <p className="text-xs text-sage-muted">Average AI Evaluation Score</p>
            <p className="font-display text-2xl font-bold text-ink mt-1">
              {avgScore != null ? `${avgScore} / 100` : "N/A"}
            </p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-full px-4 py-2 text-xs font-semibold border transition-colors ${
              statusFilter === st
                ? "bg-forest text-white border-forest"
                : "bg-white text-ink border-sage-border hover:bg-sage"
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      {error && (
        <div className="eco-card p-4 flex items-start gap-2.5 text-red-700 border-red-200 bg-red-50 text-sm">
          <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <LoadingSpinner label="Loading college activity records..." />
      ) : submissions.length === 0 ? (
        <div className="eco-card p-10 text-center text-sm text-sage-muted">
          No submissions found for this filter.
        </div>
      ) : (
        <div className="eco-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-sage-border bg-sage/40 text-xs font-bold uppercase tracking-wide text-sage-muted">
                  <th className="py-3.5 px-4">Student</th>
                  <th className="py-3.5 px-4">Activity</th>
                  <th className="py-3.5 px-4">Photos</th>
                  <th className="py-3.5 px-4">Campus Dist</th>
                  <th className="py-3.5 px-4">AI Score</th>
                  <th className="py-3.5 px-4">Status</th>
                  <th className="py-3.5 px-4 text-right">Points</th>
                  <th className="py-3.5 px-4 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-sage-border">
                {submissions.map((sub) => (
                  <tr key={sub.id} className="hover:bg-cream/70">
                    <td className="py-3.5 px-4">
                      <p className="font-semibold text-ink">{sub.student_name}</p>
                      <p className="text-xs font-mono text-sage-muted">{sub.student_register_id}</p>
                    </td>
                    <td className="py-3.5 px-4">
                      <p className="font-medium text-ink">{sub.activity_name}</p>
                      <p className="text-xs text-sage-muted">
                        {new Date(sub.created_at).toLocaleDateString()}
                      </p>
                    </td>
                    <td className="py-3.5 px-4">
                      <div className="flex gap-1.5">
                        <img
                          src={resolveAssetUrl(sub.before_image_url)}
                          alt="Before"
                          className="h-10 w-10 rounded-lg object-cover border border-sage-border"
                        />
                        <img
                          src={resolveAssetUrl(sub.after_image_url)}
                          alt="After"
                          className="h-10 w-10 rounded-lg object-cover border border-sage-border"
                        />
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-xs text-ink">
                      <p>Before: {sub.college_distance_before ?? "-"} m</p>
                      <p>After: {sub.college_distance_after ?? "-"} m</p>
                    </td>
                    <td className="py-3.5 px-4 font-semibold text-ink">
                      {sub.cleanliness_improvement_score != null
                        ? `${sub.cleanliness_improvement_score}/100`
                        : "N/A"}
                    </td>
                    <td className="py-3.5 px-4">
                      <StatusBadge status={sub.verification_status} />
                    </td>
                    <td className="py-3.5 px-4 text-right font-bold text-forest">
                      +{sub.points_awarded}
                    </td>
                    <td className="py-3.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => setSelected(sub)}
                        className="rounded-lg p-1.5 text-forest hover:bg-sage"
                        title="View verification details"
                      >
                        <Eye className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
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
                  {selected.student_name} ({selected.student_register_id}) — {selected.activity_name}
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
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <p className="text-xs font-bold uppercase text-forest">Before Activity</p>
                <img
                  src={resolveAssetUrl(selected.before_image_url)}
                  alt="Before capture"
                  className="h-48 w-full rounded-xl object-cover border border-sage-border"
                />
                <p className="text-[11px] font-mono text-sage-muted">
                  GPS: {formatCoords(selected.before_latitude, selected.before_longitude)} · Dist:{" "}
                  {selected.college_distance_before} m
                </p>
              </div>
              <div className="space-y-1.5">
                <p className="text-xs font-bold uppercase text-forest">After Activity</p>
                <img
                  src={resolveAssetUrl(selected.after_image_url)}
                  alt="After capture"
                  className="h-48 w-full rounded-xl object-cover border border-sage-border"
                />
                <p className="text-[11px] font-mono text-sage-muted">
                  GPS: {formatCoords(selected.after_latitude, selected.after_longitude)} · Dist:{" "}
                  {selected.college_distance_after} m
                </p>
              </div>
            </div>

            {selected.college_snapshot && (
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase text-forest inline-flex items-center gap-1.5">
                  <MapPin className="h-3.5 w-3.5" />
                  Campus &amp; Capture Map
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

            <div className="rounded-xl bg-sage/40 border border-sage-border p-4 text-sm space-y-1.5">
              <p className="text-xs font-bold uppercase text-forest">
                AI Evaluation {selected.ai_model ? `(${selected.ai_model})` : ""}
              </p>
              <p className="text-ink">
                {selected.ai_verification_result?.reason ||
                  selected.ai_verification_result?.cleaning_summary ||
                  selected.ai_verification_result?.activity_summary ||
                  selected.rejection_reason}
              </p>
              <p className="text-xs font-bold text-forest">
                Score: {selected.cleanliness_improvement_score ?? "N/A"} / 100 · Points Awarded: +
                {selected.points_awarded} pts
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
