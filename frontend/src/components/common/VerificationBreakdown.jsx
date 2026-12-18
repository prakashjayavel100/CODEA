import { CheckCircle2, Info, MapPin, Sparkles, XCircle } from "lucide-react";

function ScoreBar({ label, value, max }) {
  const pct = max > 0 ? Math.min(100, Math.round(((Number(value) || 0) / max) * 100)) : 0;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-[11px]">
        <span className="text-ink font-medium">{label}</span>
        <span className="font-bold text-forest">
          {value ?? 0} / {max}
        </span>
      </div>
      <div className="h-2 w-full rounded-full bg-sage overflow-hidden">
        <div
          className="h-full rounded-full bg-forest transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export default function VerificationBreakdown({ submission }) {
  if (!submission) return null;
  const ai = submission.ai_verification_result || {};
  const breakdown = ai.score_breakdown;
  const isApproved = submission.verification_status === "Approved";

  const mainReason =
    ai.reason ||
    submission.rejection_reason ||
    ai.cleaning_summary ||
    ai.activity_summary ||
    "Verification details recorded.";

  return (
    <div className="space-y-4">
      {/* Main Verdict & Detailed Reason */}
      <div
        className={`rounded-xl border p-4 text-sm space-y-1.5 ${
          isApproved
            ? "border-emerald-200 bg-emerald-50/70 text-ink"
            : submission.verification_status === "Pending Retry"
            ? "border-amber-200 bg-amber-50/70 text-ink"
            : "border-red-200 bg-red-50/70 text-ink"
        }`}
      >
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide">
          {isApproved ? (
            <CheckCircle2 className="h-4 w-4 text-forest" />
          ) : (
            <XCircle className="h-4 w-4 text-red-700" />
          )}
          <span>
            {isApproved
              ? "Why This Submission Was Approved"
              : submission.verification_status === "Pending Retry"
              ? "Why Verification Needs a Retry"
              : "Why This Submission Failed Verification"}
          </span>
        </div>
        <p className="leading-relaxed">{mainReason}</p>
        <p className="text-xs font-bold text-forest pt-1">
          Points Awarded: +{submission.points_awarded} pts
        </p>
      </div>

      {/* GPS Geofence Metrics */}
      <div className="rounded-xl border border-sage-border bg-white p-4 text-xs space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="font-bold uppercase tracking-wide text-forest inline-flex items-center gap-1.5">
            <MapPin className="h-3.5 w-3.5" />
            GPS Geofence Verification
          </span>
          <span
            className={`font-semibold ${
              submission.gps_verification_status === "Passed" ? "text-forest" : "text-red-700"
            }`}
          >
            {submission.gps_verification_status}
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
          <div className="rounded-lg bg-cream p-2.5 border border-sage-border">
            <p className="text-[11px] text-sage-muted">Before Campus Dist.</p>
            <p className="font-bold text-ink">{submission.college_distance_before ?? "-"} m</p>
          </div>
          <div className="rounded-lg bg-cream p-2.5 border border-sage-border">
            <p className="text-[11px] text-sage-muted">After Campus Dist.</p>
            <p className="font-bold text-ink">{submission.college_distance_after ?? "-"} m</p>
          </div>
          <div className="rounded-lg bg-cream p-2.5 border border-sage-border">
            <p className="text-[11px] text-sage-muted">Before ↔ After Gap</p>
            <p className="font-bold text-ink">{submission.distance_between_captures ?? "-"} m</p>
          </div>
        </div>

        {submission.gps_verification_reason && (
          <p className="text-red-700 pt-1">{submission.gps_verification_reason}</p>
        )}
      </div>

      {/* AI Vision Analysis & Rubric Breakdown */}
      {(ai.before_condition || ai.after_condition || submission.cleanliness_improvement_score != null) && (
        <div className="rounded-xl border border-sage-border bg-white p-4 text-xs space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold uppercase tracking-wide text-forest inline-flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5" />
              AI Vision Audit {submission.ai_model ? `(${submission.ai_model})` : ""}
            </span>
            {submission.cleanliness_improvement_score != null && (
              <span className="rounded-full bg-sage px-3 py-0.5 font-bold text-forest">
                Total AI Score: {submission.cleanliness_improvement_score} / 100
              </span>
            )}
          </div>

          {(ai.before_condition || ai.after_condition) && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <div className="rounded-lg bg-cream p-3 border border-sage-border">
                <p className="font-bold text-ink mb-1">Before Photo Observed</p>
                <p className="text-sage-muted leading-relaxed">{ai.before_condition}</p>
              </div>
              <div className="rounded-lg bg-cream p-3 border border-sage-border">
                <p className="font-bold text-ink mb-1">After Photo Observed</p>
                <p className="text-sage-muted leading-relaxed">{ai.after_condition}</p>
              </div>
            </div>
          )}

          {breakdown && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <ScoreBar label="Activity Relevance" value={breakdown.activity_relevance} max={25} />
              <ScoreBar label="Location Consistency" value={breakdown.location_consistency} max={25} />
              <ScoreBar label="Measurable Impact" value={breakdown.measurable_impact} max={35} />
              <ScoreBar label="Photo Clarity" value={breakdown.photo_clarity} max={15} />
            </div>
          )}

          {Array.isArray(ai.visual_evidence_details) && ai.visual_evidence_details.length > 0 && (
            <div className="pt-1">
              <p className="font-bold text-ink mb-1">Visual Evidence Checks</p>
              <ul className="list-disc list-inside space-y-1 text-sage-muted">
                {ai.visual_evidence_details.map((obs, idx) => (
                  <li key={idx}>{obs}</li>
                ))}
              </ul>
            </div>
          )}

          {Array.isArray(ai.improvement_tips) && ai.improvement_tips.length > 0 && (
            <div className="rounded-lg bg-sage/45 border border-sage-border p-3 space-y-1">
              <p className="font-bold text-forest inline-flex items-center gap-1">
                <Info className="h-3.5 w-3.5" />
                {isApproved ? "Highlights" : "How to Pass Verification"}
              </p>
              <ul className="list-disc list-inside space-y-0.5 text-ink">
                {ai.improvement_tips.map((tip, idx) => (
                  <li key={idx}>{tip}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
