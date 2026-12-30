/**
 * The mark: a job's status over time, drawn as a step trace. A low step
 * (waiting), a middle step (running), then a dot in the accent where it
 * finishes. The line takes the text colour; the dot takes the accent, so it
 * follows ACCENT_COLOR and the user's choice.
 */
export function LogoMark({ className = "h-6 w-6", title }: { className?: string; title?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      className={className}
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <path
        d="M3 25H11V16.5H19V8H23.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="26" cy="8" r="4" className="fill-accent-500" />
    </svg>
  );
}
