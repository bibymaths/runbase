"use client";

/**
 * The dashboard's charts, drawn with plain SVG and CSS (no chart library),
 * coloured with the theme's classes so they follow light and dark mode.
 */

export interface JobStats {
  days: number;
  per_day: { date: string; counts: Record<string, number> }[];
  finished: number;
  success_rate: number | null;
  by_tool: {
    slug: string;
    name: string;
    jobs: number;
    succeeded: number;
    median_seconds: number | null;
    mean_seconds: number | null;
    max_seconds: number | null;
  }[];
  queue: { pending: number; queued: number; running: number };
}

// Stacked bottom to top.
const SERIES = [
  { status: "succeeded", label: "Succeeded", className: "fill-accent-500 bg-accent-500" },
  { status: "failed", label: "Failed", className: "fill-rose-500 bg-rose-500" },
  { status: "timed_out", label: "Timed out", className: "fill-amber-500 bg-amber-500" },
  { status: "cancelled", label: "Cancelled", className: "fill-slate-400 bg-slate-400" },
  {
    status: "other",
    label: "Waiting or running",
    className: "fill-[hsl(var(--muted-foreground))] bg-[hsl(var(--muted-foreground))] opacity-40",
  },
];

function bucket(counts: Record<string, number>): Record<string, number> {
  const out: Record<string, number> = { other: 0 };
  for (const [status, n] of Object.entries(counts)) {
    if (SERIES.some((s) => s.status === status)) out[status] = n;
    else out.other += n;
  }
  return out;
}

/** Jobs created per day, stacked by status. */
export function JobsPerDay({ stats }: { stats: JobStats }) {
  const days = stats.per_day.map((d) => ({ date: d.date, counts: bucket(d.counts) }));
  const totals = days.map((d) => Object.values(d.counts).reduce((a, b) => a + b, 0));
  const max = Math.max(1, ...totals);
  const width = 100 / days.length;
  return (
    <figure className="space-y-3">
      <svg
        viewBox="0 0 100 40"
        preserveAspectRatio="none"
        className="h-40 w-full"
        role="img"
        aria-label={`Jobs per day over the last ${stats.days} days`}
      >
        {days.map((d, i) => {
          let y = 40;
          return SERIES.map(({ status, label, className }) => {
            const n = d.counts[status] ?? 0;
            if (!n) return null;
            const h = (n / max) * 38;
            y -= h;
            return (
              <rect
                key={`${d.date}-${status}`}
                x={i * width + width * 0.15}
                y={y}
                width={width * 0.7}
                height={h}
                className={className}
              >
                <title>{`${d.date}: ${n} ${label.toLowerCase()}`}</title>
              </rect>
            );
          });
        })}
      </svg>
      <figcaption className="flex flex-wrap items-center justify-between gap-3 text-xs text-[hsl(var(--muted-foreground))]">
        <span>
          {days[0]?.date} – {days[days.length - 1]?.date} · busiest day {max} job(s)
        </span>
        <span className="flex flex-wrap gap-3">
          {SERIES.map(({ status, label, className }) => (
            <span key={status} className="inline-flex items-center gap-1">
              <span className={`inline-block h-2 w-2 rounded-sm ${className}`} />
              {label}
            </span>
          ))}
        </span>
      </figcaption>
    </figure>
  );
}

function seconds(value: number | null): string {
  if (value === null) return "—";
  if (value < 60) return `${value.toFixed(1)} s`;
  if (value < 3600) return `${(value / 60).toFixed(1)} min`;
  return `${(value / 3600).toFixed(1)} h`;
}

/** Median run time per tool, with each tool's success rate. */
export function RunTimes({ stats }: { stats: JobStats }) {
  const tools = stats.by_tool.slice(0, 8);
  const max = Math.max(1, ...tools.map((t) => t.median_seconds ?? 0));
  if (tools.length === 0) {
    return <p className="text-sm text-[hsl(var(--muted-foreground))]">No finished jobs yet.</p>;
  }
  return (
    <ul className="space-y-3">
      {tools.map((t) => (
        <li key={t.slug} className="space-y-1">
          <div className="flex justify-between gap-3 text-xs">
            <span className="truncate font-medium">{t.name}</span>
            <span className="shrink-0 tabular-nums text-[hsl(var(--muted-foreground))]">
              median {seconds(t.median_seconds)} · max {seconds(t.max_seconds)} ·{" "}
              {t.succeeded}/{t.jobs} ok
            </span>
          </div>
          <div className="h-2 rounded-full bg-[hsl(var(--muted))]">
            <div
              className="h-2 rounded-full bg-accent-500"
              style={{ width: `${((t.median_seconds ?? 0) / max) * 100}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}
