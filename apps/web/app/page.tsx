import Link from "next/link";

const MODULES = [
  { href: "/jobs", label: "Jobs", desc: "Submit and track computation jobs" },
  { href: "/tools", label: "Tools", desc: "Browse available computation tools" },
  { href: "/settings", label: "Settings", desc: "Theme and preferences" },
  { href: "/admin", label: "Admin", desc: "System health and operations" },
];

export default function HomePage() {
  return (
    <div className="max-w-xl">
      <p className="text-xs font-medium uppercase tracking-widest text-accent-500">
        Computation Platform
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight leading-tight">
        AlgoCell
      </h1>
      <p className="mt-5 text-base text-[hsl(var(--muted-foreground))] leading-relaxed">
        Submit computation jobs, monitor execution, view logs, and retrieve
        results. Supports Python and C++ tools.
      </p>

      <div className="mt-12 space-y-px">
        {MODULES.map(({ href, label, desc }) => (
          <Link
            key={href}
            href={href}
            className="group flex items-center justify-between py-4 border-b border-[hsl(var(--border))] hover:border-accent-400 transition-colors"
          >
            <div>
              <span className="text-sm font-medium group-hover:text-accent-500 transition-colors">
                {label}
              </span>
              <span className="ml-3 text-sm text-[hsl(var(--muted-foreground))]">{desc}</span>
            </div>
            <span className="text-[hsl(var(--muted-foreground))] group-hover:text-accent-500 transition-colors text-sm">→</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
