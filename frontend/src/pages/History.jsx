import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Calendar, History as HistoryIcon, MapPin, RefreshCw, X } from "lucide-react";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import VerificationBreakdown from "../components/common/VerificationBreakdown";
import CollegeMap from "../components/maps/CollegeMap";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, resolveAssetUrl, studentApi } from "../services/api";
import { formatCoords } from "../utils/geo";

const FILTERS = [
  { label: "All", value: "All" },
  { label: "Approved", value: "Approved" },
  { label: "Rejected", value: "Rejected" },
  { label: "Failed Verification", value: "Failed Verification" },
  { label: "Pending Retry", value: "Pending Retry" },
];

function SubmissionPhoto({ src, alt, className }) {
  const [failed, setFailed] = useState(false);
  const resolved = resolveAssetUrl(src);

  useEffect(() => {
    setFailed(false);
  }, [src]);

  if (!resolved || failed) {
    return (
      <div
        className={`${className} flex items-center justify-center bg-cream text-[11px] font-medium text-sage-muted text-center p-2`}
      >
        Original photo unavailable
      </div>
    );
  }

  return (
    <img
      src={resolved}
      alt={alt}
      onError={() => setFailed(true)}
      className={className}
    />
  );
}

export default function History() {
  const { refreshProfile } = useAuth();
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState("All");
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [retryingId, setRetryingId] = useState(null);
  const [error, setError] = useState("");

  const loadHistory = async (activeFilter = filter) => {
    setLoading(true);
    setError("");
    try {
      const res = await studentApi.listMySubmissions(activeFilter);
      setItems(res);
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load your activity history."));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory(filter);
  }, [filter]);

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
            My Activity History
          </h1>
          <p className="text-sm text-sage-muted mt-1">
            Inspect your Before &amp; After GPS photographs, campus distance checks, AI score breakdown, and exact pass/fail reasons.
          </p>
        </div>

        <Link to="/submit" className="eco-btn-primary self-start sm:self-auto">
          Submit New Activity
        </Link>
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
        <LoadingSpinner label="Loading your submissions..." />
      ) : items.length === 0 ? (
        <div className="eco-card p-10 text-center">
          <HistoryIcon className="h-10 w-10 text-leaf mx-auto mb-3" />
          <h2 className="font-display text-lg font-bold text-ink">No submissions found</h2>
          <p className="text-sm text-sage-muted mt-1 mb-5">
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
                        {item.cleanliness_improvement_score != null
                          ? `${item.cleanliness_improvement_score}/100`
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
                  className="h-52 w-full rounded-xl object-cover border border-sage-border"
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
                  className="h-52 w-full rounded-xl object-cover border border-sage-border"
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
    </div>
  );
}
