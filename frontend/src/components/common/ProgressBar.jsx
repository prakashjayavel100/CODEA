export default function ProgressBar({ value = 0, label, rightLabel }) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  return (
    <div className="w-full">
      {(label || rightLabel) && (
        <div className="flex items-center justify-between text-xs font-medium text-sage-muted mb-1.5">
          <span>{label}</span>
          <span>{rightLabel}</span>
        </div>
      )}
      <div className="h-2.5 w-full overflow-hidden rounded-full bg-sage">
        <div
          className="h-full rounded-full bg-gradient-to-r from-forest to-leaf transition-all duration-300"
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}
