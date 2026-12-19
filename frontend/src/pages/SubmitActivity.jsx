import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Camera,
  CheckCircle2,
  MapPin,
  RefreshCw,
  Send,
  Sparkles,
} from "lucide-react";
import GpsCameraCapture from "../components/camera/GpsCameraCapture";
import LoadingSpinner from "../components/common/LoadingSpinner";
import StatusBadge from "../components/common/StatusBadge";
import SubmissionPhoto from "../components/common/SubmissionPhoto";
import VerificationBreakdown from "../components/common/VerificationBreakdown";
import CollegeMap from "../components/maps/CollegeMap";
import { useAuth } from "../context/AuthContext";
import { extractErrorMessage, studentApi } from "../services/api";
import { formatCoords, getEffectiveSameLocationLimit, haversineMeters } from "../utils/geo";

export default function SubmitActivity() {
  const [searchParams] = useSearchParams();
  const { student, refreshProfile } = useAuth();

  const [activities, setActivities] = useState([]);
  const [activityId, setActivityId] = useState("");
  const [description, setDescription] = useState("");

  const [beforeCapture, setBeforeCapture] = useState(null);
  const [afterCapture, setAfterCapture] = useState(null);
  const [activeLock, setActiveLock] = useState(null);
  const [frozenPeerSpots, setFrozenPeerSpots] = useState([]);
  const [remainingSeconds, setRemainingSeconds] = useState(0);
  const [lockingSpot, setLockingSpot] = useState(false);
  const [lockError, setLockError] = useState("");

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [retrying, setRetrying] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [recentSubmissions, setRecentSubmissions] = useState([]);

  const loadRecentSubmissions = async () => {
    try {
      const list = await studentApi.listMySubmissions("All");
      setRecentSubmissions(Array.isArray(list) ? list.slice(0, 4) : []);
    } catch {
      // Non-blocking recent list refresh
    }
  };

  const loadActiveLocks = async () => {
    try {
      const locksRes = await studentApi.getActiveLocks();
      setFrozenPeerSpots(Array.isArray(locksRes?.frozen_peer_spots) ? locksRes.frozen_peer_spots : []);
    } catch {
      // Non-blocking map lock refresh
    }
  };

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const [list, recent, locksRes] = await Promise.all([
          studentApi.listActivities(),
          studentApi.listMySubmissions("All").catch(() => []),
          studentApi.getActiveLocks().catch(() => null),
          refreshProfile().catch(() => null),
        ]);
        if (!active) return;
        setActivities(list);
        setRecentSubmissions(Array.isArray(recent) ? recent.slice(0, 4) : []);
        if (locksRes?.frozen_peer_spots) {
          setFrozenPeerSpots(locksRes.frozen_peer_spots);
        }
        const requestedId = searchParams.get("activityId");
        const matched = list.find((item) => item.id === requestedId);
        setActivityId(matched ? matched.id : list[0]?.id || "");
      } catch (err) {
        if (active) setError(extractErrorMessage(err, "Could not load eco activities."));
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => {
      active = false;
    };
  }, [searchParams]);

  useEffect(() => {
    return () => {
      if (beforeCapture?.previewUrl) URL.revokeObjectURL(beforeCapture.previewUrl);
      if (afterCapture?.previewUrl) URL.revokeObjectURL(afterCapture.previewUrl);
    };
  }, [beforeCapture, afterCapture]);

  useEffect(() => {
    if (!activeLock?.expires_at) {
      setRemainingSeconds(0);
      return undefined;
    }
    const updateTick = () => {
      const secs = Math.max(0, Math.floor((new Date(activeLock.expires_at).getTime() - Date.now()) / 1000));
      setRemainingSeconds(secs);
    };
    updateTick();
    const timer = setInterval(updateTick, 1000);
    return () => clearInterval(timer);
  }, [activeLock]);

  const handleBeforeCaptureWithLock = async (payload) => {
    setLockError("");
    setError("");
    if (!payload) {
      setBeforeCapture(null);
      setActiveLock(null);
      return;
    }
    setLockingSpot(true);
    try {
      const lock = await studentApi.acquireBeforeLock({
        latitude: payload.latitude,
        longitude: payload.longitude,
        activity_id: activityId || undefined,
      });
      if (beforeCapture?.previewUrl) URL.revokeObjectURL(beforeCapture.previewUrl);
      if (afterCapture?.previewUrl) URL.revokeObjectURL(afterCapture.previewUrl);
      setBeforeCapture(payload);
      setAfterCapture(null);
      setActiveLock(lock);
      setRemainingSeconds(Number(lock.remaining_seconds ?? 1800));
      await loadActiveLocks();
    } catch (err) {
      if (payload.previewUrl) URL.revokeObjectURL(payload.previewUrl);
      setBeforeCapture(null);
      setAfterCapture(null);
      setActiveLock(null);
      setLockError(
        extractErrorMessage(
          err,
          "Could not reserve this 10m Before Activity location. Please move to an unreserved campus spot."
        )
      );
      await loadActiveLocks();
    } finally {
      setLockingSpot(false);
    }
  };

  const handleRetakeBefore = async () => {
    setLockError("");
    if (beforeCapture?.previewUrl) URL.revokeObjectURL(beforeCapture.previewUrl);
    if (afterCapture?.previewUrl) URL.revokeObjectURL(afterCapture.previewUrl);
    setBeforeCapture(null);
    setAfterCapture(null);
    setActiveLock(null);
    setRemainingSeconds(0);
    try {
      await studentApi.releaseBeforeLock();
      await loadActiveLocks();
    } catch {
      // Safe best-effort release
    }
  };

  const collegeLocation = student?.college_location;
  const distanceBetween =
    beforeCapture && afterCapture
      ? haversineMeters(
          beforeCapture.latitude,
          beforeCapture.longitude,
          afterCapture.latitude,
          afterCapture.longitude
        )
      : null;
  const effectiveSameLocLimit = getEffectiveSameLocationLimit(
    beforeCapture?.accuracy,
    afterCapture?.accuracy,
    50
  );

  const readyToSubmit = Boolean(
    activityId &&
      beforeCapture?.file &&
      beforeCapture?.latitude != null &&
      activeLock &&
      remainingSeconds > 0 &&
      afterCapture?.file &&
      afterCapture?.latitude != null &&
      description.trim().length >= 5
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);

    if (!readyToSubmit) {
      setError(
        "Please capture both Before and After GPS photographs using the in-app camera and enter a description."
      );
      return;
    }

    const formData = new FormData();
    formData.append("activity_id", activityId);
    formData.append("description", description.trim());
    formData.append("before_image", beforeCapture.file);
    formData.append("after_image", afterCapture.file);
    formData.append("before_latitude", String(beforeCapture.latitude));
    formData.append("before_longitude", String(beforeCapture.longitude));
    if (beforeCapture.accuracy != null) {
      formData.append("before_accuracy", String(beforeCapture.accuracy));
    }
    formData.append("before_timestamp", beforeCapture.timestamp);
    formData.append("after_latitude", String(afterCapture.latitude));
    formData.append("after_longitude", String(afterCapture.longitude));
    if (afterCapture.accuracy != null) {
      formData.append("after_accuracy", String(afterCapture.accuracy));
    }
    formData.append("after_timestamp", afterCapture.timestamp);

    setSubmitting(true);
    try {
      const submission = await studentApi.submitGpsActivity(formData);
      setResult(submission);
      setDescription("");
      setBeforeCapture(null);
      setAfterCapture(null);
      setActiveLock(null);
      setRemainingSeconds(0);
      await Promise.all([refreshProfile(), loadRecentSubmissions(), loadActiveLocks()]);
    } catch (err) {
      setError(extractErrorMessage(err, "Submission failed. Please check your GPS captures and try again."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleRetryAi = async () => {
    if (!result?.id) return;
    setRetrying(true);
    setError("");
    try {
      const updated = await studentApi.retrySubmission(result.id);
      setResult(updated);
      await Promise.all([refreshProfile(), loadRecentSubmissions()]);
    } catch (err) {
      setError(extractErrorMessage(err, "Retry failed. Please try again shortly."));
    } finally {
      setRetrying(false);
    }
  };

  if (loading) {
    return <LoadingSpinner label="Preparing GPS verification camera..." />;
  }

  const selectedActivity = activities.find((a) => a.id === activityId);

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div>
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-forest uppercase tracking-wide">
          <Camera className="h-3.5 w-3.5" />
          Live GPS Camera Submission
        </span>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-ink mt-1">
          Submit Environmental Activity
        </h1>
      </div>

      {/* Honest In-Flight Verification Progress (never claims approval before backend responds) */}
      {submitting && (
        <div className="eco-card p-6 border-forest/30 bg-sage/40 space-y-3">
          <div className="flex items-center gap-2.5">
            <RefreshCw className="h-5 w-5 text-forest animate-spin" />
            <h2 className="font-display text-base font-bold text-ink">
              Verifying Your Environmental Activity...
            </h2>
          </div>
          <ul className="text-xs text-ink space-y-1.5 list-disc list-inside">
            <li>
              Checking college GPS location ({Math.round(collegeLocation?.allowed_radius_meters || 300)}m perimeter &amp;{" "}
              {Math.round(collegeLocation?.max_gps_accuracy_meters || 150)}m accuracy limit)...
            </li>
            <li>Uploading Before &amp; After photos to centralized MongoDB storage...</li>
            <li>Running YOLO object detection &amp; drawing bounding boxes on both images...</li>
            <li>Checking activity relevance against selected eco-activity rubric...</li>
            <li>Comparing Before &amp; After evidence with Groq Qwen Vision...</li>
            <li>Awaiting final backend verification decision...</li>
          </ul>
        </div>
      )}

      {/* Automatic Verification Result Banner */}
      {result && (
        <div className="eco-card p-6 border-forest/35 bg-sage/35 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              {result.verification_status === "Approved" ? (
                <CheckCircle2 className="h-6 w-6 text-forest" />
              ) : (
                <AlertCircle className="h-6 w-6 text-amber-700" />
              )}
              <div>
                <h2 className="font-display text-lg font-bold text-ink">
                  {result.activity_name} — Verification Result
                </h2>
                <p className="text-xs text-sage-muted">
                  Submitted {new Date(result.created_at).toLocaleString()}
                </p>
              </div>
            </div>
            <StatusBadge status={result.verification_status} />
          </div>

          <VerificationBreakdown
            submission={result}
            currentStudentPoints={student?.total_points}
            showOriginalImages={true}
          />

          <div className="flex flex-wrap gap-3">
            {result.can_retry_ai && (
              <button
                type="button"
                disabled={retrying}
                onClick={handleRetryAi}
                className="eco-btn-primary text-xs"
              >
                <RefreshCw className={`h-4 w-4 ${retrying ? "animate-spin" : ""}`} />
                {retrying ? "Retrying AI Evaluation..." : "Retry AI Verification"}
              </button>
            )}
            <Link to="/history" className="eco-btn-secondary text-xs">
              View in My History
            </Link>
            <Link to="/leaderboard" className="eco-btn-secondary text-xs">
              View Live Leaderboard
            </Link>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <form onSubmit={handleSubmit} className="eco-card p-6 sm:p-7 lg:col-span-2 space-y-6">
          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700">
              <AlertCircle className="h-4.5 w-4.5 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Step 1: Select Activity */}
          <div>
            <label htmlFor="activity-select" className="block text-xs font-bold uppercase tracking-wide text-forest mb-2">
              Step 1 · Select Environmental Activity
            </label>
            <select
              id="activity-select"
              value={activityId}
              onChange={(e) => setActivityId(e.target.value)}
              className="eco-input"
            >
              {activities.map((act) => (
                <option key={act.id} value={act.id}>
                  {act.activity_name} (+{act.points} pts · {act.difficulty})
                </option>
              ))}
            </select>
          </div>

          {/* Step 2: Compulsory Before & After GPS Camera Captures */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-bold uppercase tracking-wide text-forest">
                Step 2 · Capture Before &amp; After GPS Photos
              </span>
              {distanceBetween != null && (
                <span
                  className={`text-xs font-semibold ${
                    distanceBetween <= effectiveSameLocLimit ? "text-forest" : "text-red-700"
                  }`}
                >
                  Distance between captures: {distanceBetween} m (limit {effectiveSameLocLimit} m)
                </span>
              )}
            </div>

            <GpsCameraCapture
              beforeCapture={beforeCapture}
              afterCapture={afterCapture}
              onCaptureBefore={handleBeforeCaptureWithLock}
              onCaptureAfter={setAfterCapture}
              onRetakeBefore={handleRetakeBefore}
              activeLock={activeLock}
              remainingSeconds={remainingSeconds}
              lockingSpot={lockingSpot}
              lockError={lockError}
              collegeLocation={collegeLocation}
              disabled={submitting}
            />
          </div>

          {/* Step 3: Description */}
          <div>
            <label htmlFor="activity-description" className="block text-xs font-bold uppercase tracking-wide text-forest mb-2">
              Step 3 · Activity Notes
            </label>
            <textarea
              id="activity-description"
              rows={3}
              required
              maxLength={500}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Briefly describe the location on campus and what environmental action you completed..."
              className="eco-input resize-none"
            />
            <p className="text-[11px] text-sage-muted mt-1 text-right">
              {description.length} / 500 characters
            </p>
          </div>

          <button
            type="submit"
            disabled={submitting || !readyToSubmit}
            className="eco-btn-primary w-full py-3"
          >
            <Send className="h-4 w-4" />
            <span>
              {submitting
                ? "Running GPS & Qwen AI Verification..."
                : readyToSubmit
                ? "Submit for Automatic Verification"
                : "Capture Both Before & After GPS Photos to Submit"}
            </span>
          </button>
        </form>

        {/* Right Sidebar: Leaflet Geofence Map & Activity Guide */}
        <aside className="space-y-4">
          {collegeLocation && (
            <div className="eco-card p-5 space-y-3">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-forest">
                <MapPin className="h-4 w-4" />
                Campus Geofence Map
              </div>
              <CollegeMap
                collegeLat={collegeLocation.latitude}
                collegeLng={collegeLocation.longitude}
                collegeName={collegeLocation.college_name}
                radiusMeters={collegeLocation.allowed_radius_meters || 300}
                beforePoint={
                  beforeCapture
                    ? {
                        latitude: beforeCapture.latitude,
                        longitude: beforeCapture.longitude,
                        distance: haversineMeters(
                          collegeLocation.latitude,
                          collegeLocation.longitude,
                          beforeCapture.latitude,
                          beforeCapture.longitude
                        ),
                      }
                    : null
                }
                afterPoint={
                  afterCapture
                    ? {
                        latitude: afterCapture.latitude,
                        longitude: afterCapture.longitude,
                        distance: haversineMeters(
                          collegeLocation.latitude,
                          collegeLocation.longitude,
                          afterCapture.latitude,
                          afterCapture.longitude
                        ),
                      }
                    : null
                }
                frozenSpots={frozenPeerSpots}
                heightClass="h-60"
              />
              <p className="text-[11px] text-sage-muted font-mono">
                Campus Center: {formatCoords(collegeLocation.latitude, collegeLocation.longitude)} ·
                Radius: {Math.round(collegeLocation.allowed_radius_meters || 300)} m · Max Accuracy:{" "}
                {Math.round(collegeLocation.max_gps_accuracy_meters || 300)} m
              </p>
            </div>
          )}

          {selectedActivity && (
            <div className="eco-card overflow-hidden">
              <img
                src={selectedActivity.image_url}
                alt={selectedActivity.activity_name}
                className="h-36 w-full object-cover"
              />
              <div className="p-5 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display font-bold text-ink">
                    {selectedActivity.activity_name}
                  </h3>
                  <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-bold text-forest">
                    +{selectedActivity.points} pts
                  </span>
                </div>
                <p className="text-xs text-sage-muted leading-relaxed">
                  {selectedActivity.required_proof}
                </p>
              </div>
            </div>
          )}

          <div className="eco-card p-5 bg-sage/40 space-y-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-forest">
              <Sparkles className="h-4 w-4" />
              Automatic Grading Rules
            </div>
            <ul className="text-xs text-sage-muted space-y-1 list-disc list-inside">
              <li>Both Before &amp; After camera photos required</li>
              <li>Both GPS captures within {Math.round(collegeLocation?.allowed_radius_meters || 300)}m of campus</li>
              <li>GPS accuracy within {Math.round(collegeLocation?.max_gps_accuracy_meters || 150)}m</li>
              <li>Capture spots within {effectiveSameLocLimit}m (same spot + GPS buffer)</li>
              <li>Groq Qwen AI score &ge; {selectedActivity?.minimum_ai_score || 60}/100</li>
            </ul>
          </div>
        </aside>
      </div>

      {recentSubmissions.length > 0 && (
        <section className="eco-card p-6 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="font-display text-lg font-bold text-ink">
                Recent Submissions Synced to Database
              </h2>
              <p className="text-xs text-sage-muted">
                Photos uploaded from either mobile or desktop web are stored centrally and appear here immediately.
              </p>
            </div>
            <Link to="/history" className="text-xs font-semibold text-forest hover:underline">
              Full History →
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {recentSubmissions.map((sub) => (
              <div
                key={sub.id}
                className="rounded-xl border border-sage-border bg-cream/60 p-3.5 space-y-2.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display font-bold text-sm text-ink">
                    {sub.activity_name}
                  </span>
                  <StatusBadge status={sub.verification_status} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <SubmissionPhoto
                    src={sub.before_image_url}
                    alt="Before photo"
                    className="h-24 w-full rounded-lg border border-sage-border bg-white"
                  />
                  <SubmissionPhoto
                    src={sub.after_image_url}
                    alt="After photo"
                    className="h-24 w-full rounded-lg border border-sage-border bg-white"
                  />
                </div>
                <p className="text-[11px] text-sage-muted truncate">
                  {new Date(sub.created_at).toLocaleString()} · +{sub.points_awarded} pts
                </p>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
