import { useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const STATUS_CLASSES = {
  completed: "bg-forest text-white border-forest font-bold",
  partial: "bg-amber-100 text-amber-900 border-amber-300 font-semibold",
  pending: "bg-amber-50 text-amber-800 border-amber-200 font-medium",
  missed: "bg-rose-50 text-rose-700 border-rose-200 font-medium",
  future: "bg-slate-100 text-slate-400 border-slate-200",
  none: "bg-slate-100 text-slate-400 border-slate-200",
};

const STATUS_LABELS = {
  completed: "Completed",
  partial: "Partially completed / pending",
  pending: "In progress today",
  missed: "Required work missed",
  future: "Upcoming / no assignment yet",
  none: "No requirement assigned",
};

export default function StreakCalendar({ calendarData, onMonthChange, loading = false }) {
  const [selectedDay, setSelectedDay] = useState(null);

  if (!calendarData) return null;

  const { month, first_weekday = 0, days = [], timezone = "Asia/Kolkata" } = calendarData;

  const shiftMonth = (delta) => {
    if (!onMonthChange || !month) return;
    const [yStr, mStr] = month.split("-");
    const d = new Date(Number(yStr), Number(mStr) - 1 + delta, 1);
    const nextMonth = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
    setSelectedDay(null);
    onMonthChange(nextMonth);
  };

  const monthLabel = (() => {
    if (!month) return "";
    const [yStr, mStr] = month.split("-");
    return new Date(Number(yStr), Number(mStr) - 1, 1).toLocaleDateString("en-IN", {
      month: "long",
      year: "numeric",
    });
  })();

  const blanks = Array.from({ length: first_weekday }, (_, idx) => idx);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-2 text-sm font-bold text-ink">
          <CalendarDays className="h-4 w-4 text-forest" />
          <span>{monthLabel}</span>
          <span className="text-[11px] font-medium text-sage-muted">({timezone})</span>
        </div>

        {onMonthChange && (
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={loading}
              onClick={() => shiftMonth(-1)}
              className="rounded-lg border border-sage-border bg-white p-1.5 text-ink hover:bg-sage disabled:opacity-50"
              aria-label="Previous month"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => shiftMonth(1)}
              className="rounded-lg border border-sage-border bg-white p-1.5 text-ink hover:bg-sage disabled:opacity-50"
              aria-label="Next month"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {/* Legend */}
      <div className="flex flex-wrap items-center gap-3 text-[11px] text-sage-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-forest inline-block" /> Completed
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-amber-200 border border-amber-400 inline-block" /> Partial / Pending
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-rose-100 border border-rose-300 inline-block" /> Missed
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded bg-slate-200 inline-block" /> Future / No Requirement
        </span>
      </div>

      {/* Grid */}
      <div className="grid grid-cols-7 gap-1.5 text-center">
        {WEEKDAYS.map((w) => (
          <div key={w} className="text-[11px] font-bold text-sage-muted py-1">
            {w}
          </div>
        ))}
        {blanks.map((b) => (
          <div key={`blank-${b}`} className="h-9 sm:h-10" />
        ))}
        {days.map((cell) => {
          const cls = STATUS_CLASSES[cell.status] || STATUS_CLASSES.none;
          const isSelected = selectedDay?.date === cell.date;
          return (
            <button
              key={cell.date}
              type="button"
              onClick={() => setSelectedDay(cell)}
              title={`${cell.date}: ${STATUS_LABELS[cell.status] || cell.status}`}
              className={`h-9 sm:h-10 rounded-lg border text-xs flex flex-col items-center justify-center transition-transform ${cls} ${
                isSelected ? "ring-2 ring-forest ring-offset-1" : "hover:scale-[1.03]"
              }`}
            >
              <span>{cell.day}</span>
            </button>
          );
        })}
      </div>

      {selectedDay && (
        <div className="rounded-xl bg-cream border border-sage-border px-3.5 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
          <div>
            <strong className="text-ink">{selectedDay.date}</strong> ·{" "}
            <span className="text-forest font-semibold">
              {STATUS_LABELS[selectedDay.status] || selectedDay.status}
            </span>
          </div>
          <div className="text-sage-muted">
            Eco: <strong className="text-ink">{selectedDay.eco_approved_count}/{selectedDay.required_eco}</strong> · Quiz:{" "}
            <strong className="text-ink">{selectedDay.quiz_completed_count}/{selectedDay.required_quiz}</strong>
            {selectedDay.streak_value > 0 && (
              <>
                {" "}
                · Streak: <strong className="text-forest">{selectedDay.streak_value}d</strong>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
