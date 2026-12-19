import { Award, CheckCircle2, Clock, MapPin, ScanSearch, Sparkles, XCircle } from "lucide-react";
import { formatCoords } from "../../utils/geo";
import SubmissionPhoto from "./SubmissionPhoto";

function truncateShort(text, maxLen = 160) {
  if (!text) return "";
  const clean = String(text).replace(/\s+/g, " ").trim();
  if (clean.length <= maxLen) return clean;
  return `${clean.slice(0, maxLen - 1).trimEnd()}…`;
}

function getToneClasses(tone) {
  if (tone === "green") {
    return {
      card: "border-emerald-400 bg-emerald-50/90 text-emerald-950",
      badge: "bg-forest text-white",
      title: "text-forest",
      sub: "text-emerald-900",
    };
  }
  if (tone === "amber") {
    return {
      card: "border-amber-300 bg-amber-50/90 text-amber-950",
      badge: "bg-amber-600 text-white",
      title: "text-amber-800",
      sub: "text-amber-900",
    };
  }
  return {
    card: "border-red-300 bg-red-50/90 text-red-950",
    badge: "bg-red-700 text-white",
    title: "text-red-700",
    sub: "text-red-900",
  };
}

function DetectionChips({ detections = [], isAfter = false }) {
  if (!Array.isArray(detections) || detections.length === 0) {
    return (
      <p className="text-xs font-medium text-sage-muted">
        No objects detected above threshold
      </p>
    );
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {detections.slice(0, 6).map((det, idx) => (
        <span
          key={idx}
          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
            isAfter
              ? "bg-emerald-50 border-emerald-200 text-forest"
              : "bg-amber-50 border-amber-200 text-amber-900"
          }`}
        >
          {det.label} · {det.confidence}%
        </span>
      ))}
    </div>
  );
}

export default function VerificationBreakdown({
  submission,
  currentStudentPoints = null,
  showOriginalImages = false,
}) {
  if (!submission) return null;

  const ai = submission.ai_verification_result || {};
  const isApproved = submission.verification_status === "Approved";
  const isPending = submission.verification_status === "Pending Retry";
  const gpsPassed = submission.gps_verification_status === "Passed";
  const isCleaning = submission.activity_type === "cleaning";

  const displayScore = isCleaning
    ? submission.improvement_score ?? submission.cleanliness_improvement_score
    : submission.activity_verification_score ?? ai.activity_score;

  const gradeLabel = ai.grade || (isApproved ? "A" : isPending ? "-" : "F");
  const totalBalance = currentStudentPoints ?? submission.student_total_points ?? 0;

  const yoloBefore = submission.yolo_detection_result?.before_detections || [];
  const yoloAfter = submission.yolo_detection_result?.after_detections || [];
  const yoloComp = submission.yolo_detection_result?.comparison;

  const beforeLatLng = formatCoords(submission.before_latitude, submission.before_longitude);
  const afterLatLng = formatCoords(submission.after_latitude, submission.after_longitude);

  // Box 1: College Location & GPS Check
  const gpsTone = getToneClasses(gpsPassed ? "green" : "red");

  // Box 2: Activity Image Verification
  const activityMatched = gpsPassed && ai.activity_match === true && isApproved;
  const activityTone = getToneClasses(
    !gpsPassed ? "red" : isPending ? "amber" : activityMatched ? "green" : "red"
  );
  let activityHeadline = `Images match '${submission.activity_name}'`;
  if (!gpsPassed) {
    activityHeadline = "Skipped (Location check failed)";
  } else if (isPending) {
    activityHeadline = "Pending AI Verification";
  } else if (!activityMatched) {
    activityHeadline = `Images do not match '${submission.activity_name}'`;
  }

  // Box 3: Final Verification & Score Reason
  const finalTone = getToneClasses(isApproved ? "green" : isPending ? "amber" : "red");
  const finalStatusText = isApproved
    ? "PASSED · Approved"
    : isPending
    ? "PENDING · Retry"
    : `FAILED · ${submission.verification_status}`;

  // Box 4: Total Points & Grade
  const pointsTone = getToneClasses(isApproved ? "green" : isPending ? "amber" : "red");

  const mainReason =
    ai.reason ||
    submission.rejection_reason ||
    ai.cleaning_summary ||
    ai.activity_summary ||
    "";

  const cleanedList = Array.isArray(ai.cleaned_items) ? ai.cleaned_items.slice(0, 3) : [];
  const remainingList = Array.isArray(ai.remaining_items) ? ai.remaining_items.slice(0, 3) : [];

  let pointsExplanation = "Verification did not pass · 0 pts awarded.";
  if (isApproved) {
    if (
      submission.activity_points &&
      submission.points_awarded < submission.activity_points &&
      displayScore != null
    ) {
      pointsExplanation = `Score ${displayScore}/100 (partial completion) → ${displayScore}% of ${submission.activity_points} pts = +${submission.points_awarded} pts.`;
    } else if (displayScore != null) {
      pointsExplanation = `Score ${displayScore}/100 (≥80 full credit) → Full +${submission.points_awarded} pts awarded.`;
    } else {
      pointsExplanation = `Verified & approved → +${submission.points_awarded} pts awarded.`;
    }
  } else if (isPending) {
    pointsExplanation = "Awaiting AI retry · 0 pts awarded yet.";
  }

  return (
    <div className="space-y-4">
      {/* 4 Images View: Before, After, YOLO Before, YOLO After */}
      <div className="rounded-xl border border-sage-border bg-white p-4 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs sm:text-sm font-bold uppercase tracking-wide text-forest inline-flex items-center gap-1.5">
            <ScanSearch className="h-4 w-4" />
            {showOriginalImages ? "Captured & YOLO Object Detection Photos (4)" : "YOLO Object Detection Photos"}
          </span>
          {yoloComp && (
            <span className="rounded-full bg-sage px-2.5 py-0.5 text-xs font-semibold text-ink">
              Objects: {yoloComp.before_total_objects ?? 0} Before →{" "}
              {yoloComp.after_total_objects ?? 0} After
              {yoloComp.waste_reduction_percent != null
                ? ` (${Math.round(yoloComp.waste_reduction_percent)}% reduction)`
                : ""}
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
          {showOriginalImages && (
            <>
              <div className="space-y-1">
                <p className="text-xs font-bold uppercase text-forest">1. Before Activity</p>
                <SubmissionPhoto
                  src={submission.before_image_url}
                  alt="Before activity"
                  fit="contain"
                  zoomable={true}
                  className="h-56 w-full rounded-xl border border-sage-border bg-ink/5"
                />
              </div>
              <div className="space-y-1">
                <p className="text-xs font-bold uppercase text-forest">2. After Activity</p>
                <SubmissionPhoto
                  src={submission.after_image_url}
                  alt="After activity"
                  fit="contain"
                  zoomable={true}
                  className="h-56 w-full rounded-xl border border-sage-border bg-ink/5"
                />
              </div>
            </>
          )}

          {submission.before_annotated_image_url && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-bold uppercase text-ink">
                  {showOriginalImages ? "3. YOLO Detection — Before (%)" : "YOLO Detection — Before (%)"}
                </p>
                {yoloComp?.before_avg_confidence > 0 && (
                  <span className="text-xs font-semibold text-amber-800">
                    Avg {yoloComp.before_avg_confidence}%
                  </span>
                )}
              </div>
              <SubmissionPhoto
                src={submission.before_annotated_image_url}
                alt="YOLO annotated before activity"
                fit="contain"
                zoomable={true}
                className="h-56 w-full rounded-xl border border-sage-border bg-ink/5"
              />
              <DetectionChips detections={yoloBefore} />
            </div>
          )}

          {submission.after_annotated_image_url && (
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs font-bold uppercase text-ink">
                  {showOriginalImages ? "4. YOLO Detection — After (%)" : "YOLO Detection — After (%)"}
                </p>
                {yoloComp?.after_avg_confidence > 0 && (
                  <span className="text-xs font-semibold text-forest">
                    Avg {yoloComp.after_avg_confidence}%
                  </span>
                )}
              </div>
              <SubmissionPhoto
                src={submission.after_annotated_image_url}
                alt="YOLO annotated after activity"
                fit="contain"
                zoomable={true}
                className="h-56 w-full rounded-xl border border-sage-border bg-ink/5"
              />
              <DetectionChips detections={yoloAfter} isAfter={true} />
            </div>
          )}
        </div>
      </div>

      {/* 4 Clean Highlighted Verification Boxes (Balanced Text Size) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {/* Box 1: College Location & GPS Check */}
        <div className={`rounded-xl border-2 p-4 space-y-2 ${gpsTone.card}`}>
          <div className="flex items-center justify-between gap-2">
            <span className={`font-display text-sm font-bold inline-flex items-center gap-1.5 ${gpsTone.title}`}>
              <MapPin className="h-4 w-4 shrink-0" />
              College Location &amp; GPS Check
            </span>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${gpsTone.badge}`}>
              {gpsPassed ? "Passed" : "Failed"}
            </span>
          </div>
          <p className="font-display text-base sm:text-lg font-bold leading-snug">
            Before ({submission.college_distance_before ?? "-"} m) · After (
            {submission.college_distance_after ?? "-"} m)
          </p>
          <div className={`text-xs space-y-0.5 font-mono ${gpsTone.sub}`}>
            <p>Before Lat/Lng: {beforeLatLng}</p>
            <p>After Lat/Lng: {afterLatLng}</p>
          </div>
          <p className={`text-xs ${gpsTone.sub}`}>
            {gpsPassed
              ? `Spot Gap: ${submission.distance_between_captures ?? 0} m · Accuracy: ±${Math.round(
                  submission.before_accuracy ?? 0
                )} m / ±${Math.round(submission.after_accuracy ?? 0)} m`
              : truncateShort(submission.gps_verification_reason, 130)}
          </p>
        </div>

        {/* Box 2: Activity Image Verification */}
        <div className={`rounded-xl border-2 p-4 space-y-2 ${activityTone.card}`}>
          <div className="flex items-center justify-between gap-2">
            <span className={`font-display text-sm font-bold inline-flex items-center gap-1.5 ${activityTone.title}`}>
              <Sparkles className="h-4 w-4 shrink-0" />
              Activity Image Verification
            </span>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${activityTone.badge}`}>
              {!gpsPassed ? "Skipped" : isPending ? "Pending" : activityMatched ? "Matched" : "Mismatch"}
            </span>
          </div>
          <p className="font-display text-base sm:text-lg font-bold leading-snug">
            {activityHeadline}
          </p>
          {(ai.before_condition || ai.after_condition) ? (
            <div className={`text-xs space-y-1 leading-relaxed ${activityTone.sub}`}>
              {ai.before_condition && (
                <p>
                  <strong>Before:</strong> {truncateShort(ai.before_condition, 135)}
                </p>
              )}
              {ai.after_condition && (
                <p>
                  <strong>After:</strong> {truncateShort(ai.after_condition, 135)}
                </p>
              )}
            </div>
          ) : (
            mainReason && <p className={`text-xs leading-relaxed ${activityTone.sub}`}>{truncateShort(mainReason, 140)}</p>
          )}
        </div>

        {/* Box 3: Final Verification + Why This Score / 100 */}
        <div className={`rounded-xl border-2 p-4 space-y-2 ${finalTone.card}`}>
          <div className="flex items-center justify-between gap-2">
            <span className={`font-display text-sm font-bold inline-flex items-center gap-1.5 ${finalTone.title}`}>
              {isApproved ? (
                <CheckCircle2 className="h-4 w-4 shrink-0" />
              ) : isPending ? (
                <Clock className="h-4 w-4 shrink-0" />
              ) : (
                <XCircle className="h-4 w-4 shrink-0" />
              )}
              Final Verification
            </span>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${finalTone.badge}`}>
              Grade {gradeLabel}
            </span>
          </div>
          <p className="font-display text-base sm:text-lg font-bold leading-snug">
            {finalStatusText}
            {displayScore != null ? ` · Score ${displayScore}/100` : ""}
          </p>
          <div className={`text-xs space-y-1 leading-relaxed ${finalTone.sub}`}>
            {mainReason && (
              <p>
                <strong>Why {displayScore != null ? `${displayScore}/100` : "this result"}:</strong>{" "}
                {truncateShort(mainReason, 190)}
              </p>
            )}
            {cleanedList.length > 0 && (
              <p>
                <strong>Done:</strong> {cleanedList.join("; ")}
              </p>
            )}
            {remainingList.length > 0 && (
              <p>
                <strong>Remaining / Deducted:</strong> {remainingList.join("; ")}
              </p>
            )}
          </div>
        </div>

        {/* Box 4: Total Points & Grade */}
        <div className={`rounded-xl border-2 p-4 space-y-2 ${pointsTone.card}`}>
          <div className="flex items-center justify-between gap-2">
            <span className={`font-display text-sm font-bold inline-flex items-center gap-1.5 ${pointsTone.title}`}>
              <Award className="h-4 w-4 shrink-0" />
              Total Points &amp; Grade
            </span>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${pointsTone.badge}`}>
              Grade {gradeLabel}
            </span>
          </div>
          <p className="font-display text-lg sm:text-xl font-extrabold leading-snug">
            +{submission.points_awarded} pts
            {submission.activity_points ? ` / ${submission.activity_points} pts` : ""}
          </p>
          <p className={`text-xs font-semibold ${pointsTone.sub}`}>{pointsExplanation}</p>
          <p className={`text-sm font-bold pt-0.5 ${pointsTone.sub}`}>
            Total Balance: {totalBalance} pts · Grade: {gradeLabel}
          </p>
        </div>
      </div>
    </div>
  );
}
