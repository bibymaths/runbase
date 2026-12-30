import type { Sweep } from "@/types";

// The same status colours as the dashboard's chart.
const ORDER = [
  { status: "succeeded", className: "bg-accent-500", label: "succeeded" },
  { status: "failed", className: "bg-rose-500", label: "failed" },
  { status: "timed_out", className: "bg-amber-500", label: "timed out" },
  { status: "cancelled", className: "bg-slate-400", label: "cancelled" },
  { status: "running", className: "bg-accent-500/50", label: "running" },
  { status: "queued", className: "bg-[hsl(var(--muted-foreground))]/40", label: "queued" },
  { status: "pending", className: "bg-[hsl(var(--muted-foreground))]/25", label: "waiting" },
] as const;

/** A sweep's jobs as one bar, by status, with the counts in words. */
export function SweepProgress({ sweep }: { sweep: Sweep }) {
  const total = Math.max(sweep.total, 1);
  const parts = ORDER.filter(({ status }) => (sweep.counts[status] ?? 0) > 0);
  return (
    <div className="space-y-1.5">
      <div
        className="flex h-2.5 overflow-hidden rounded-full bg-[hsl(var(--muted))]"
        role="img"
        aria-label={parts.map(({ status, label }) => `${sweep.counts[status]} ${label}`).join(", ")}
      >
        {parts.map(({ status, className }) => (
          <div
            key={status}
            className={className}
            style={{ width: `${((sweep.counts[status] ?? 0) / total) * 100}%` }}
          />
        ))}
      </div>
      <p className="text-xs text-[hsl(var(--muted-foreground))]">
        {parts.map(({ status, label }) => `${sweep.counts[status]} ${label}`).join(", ") ||
          "no jobs"}
      </p>
    </div>
  );
}
