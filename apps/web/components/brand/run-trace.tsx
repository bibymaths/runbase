/**
 * The landing page's one moment: a single job's life drawn as a step trace,
 * from submitted to succeeded, played once when the page loads (still for
 * anyone who prefers reduced motion). The states and the order are the real
 * ones a job passes through; the times are an example.
 */
const STEPS = [
  { status: "Submitted", detail: "inputs checked", x: 20, y: 112 },
  { status: "Queued", detail: "after 0.4 s", x: 180, y: 84 },
  { status: "Running", detail: "after 1.2 s", x: 340, y: 56 },
  { status: "Succeeded", detail: "after 38 s, 3 outputs kept", x: 560, y: 28 },
];

const PATH = STEPS.map((s, i) => {
  const next = STEPS[i + 1];
  return next ? `M${s.x} ${s.y}H${next.x}V${next.y}` : "";
}).join("");

export function RunTrace() {
  return (
    <figure className="run-trace">
      {/* Narrow screens: the same steps, down a rail. */}
      <ol className="space-y-5 border-l-2 border-current pl-5 sm:hidden">
        {STEPS.map((s, i) => (
          <li key={s.status} className="relative">
            <span
              className={`absolute -left-[1.85rem] top-1 h-3.5 w-3.5 rounded-full ${
                i === STEPS.length - 1
                  ? "bg-accent-500"
                  : "border-2 border-current bg-[hsl(var(--background))]"
              }`}
              aria-hidden="true"
            />
            <p className="font-medium">{s.status}</p>
            <p className="text-sm text-[hsl(var(--muted-foreground))]">{s.detail}</p>
          </li>
        ))}
      </ol>
      <svg
        viewBox="0 0 640 150"
        className="hidden w-full overflow-visible sm:block"
        role="img"
        aria-label="One job: submitted, queued after 0.4 seconds, running after 1.2 seconds, succeeded after 38 seconds with 3 outputs kept"
      >
        <path d={PATH} className="run-trace__line" pathLength={1} />
        {STEPS.map((s, i) => {
          const last = i === STEPS.length - 1;
          return (
            <g key={s.status} className="run-trace__stop" style={{ animationDelay: `${0.25 + i * 0.45}s` }}>
              <circle
                cx={s.x}
                cy={s.y}
                r={last ? 9 : 5}
                className={last ? "fill-accent-500" : "fill-[hsl(var(--background))] stroke-current"}
                strokeWidth={last ? 0 : 2.5}
              />
              {/* Right of the stop, under its own step: clear of the riser below. */}
              <text x={s.x + 16} y={s.y + 24} className="run-trace__status">
                {s.status}
              </text>
              <text x={s.x + 16} y={s.y + 40} className="run-trace__detail">
                {s.detail}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}
