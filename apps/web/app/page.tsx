import Link from "next/link";
import { ArrowRight, Cpu, FlaskConical, Settings2, ShieldCheck } from "lucide-react";
import { projectName } from "@/lib/project";

const MODULES = [
  {
    href: "/dashboard",
    label: "Dashboard",
    desc: "Overview of system status and recent activity",
    icon: FlaskConical,
  },
  {
    href: "/jobs",
    label: "Jobs",
    desc: "Submit, monitor, and retrieve computation job results",
    icon: Cpu,
  },
  {
    href: "/tools",
    label: "Tools",
    desc: "Browse and run available computation tools",
    icon: Settings2,
  },
  {
    href: "/admin",
    label: "Admin",
    desc: "System health, queue depth, and operations",
    icon: ShieldCheck,
  },
];

export default function HomePage() {
  return (
    <div className="max-w-xl">
      <p className="text-xs font-medium uppercase tracking-widest text-accent-500">
        Computation Platform
      </p>
      <h1 className="mt-3 text-4xl font-semibold tracking-tight leading-tight">
        {projectName}
      </h1>
      <p className="mt-5 text-base text-[hsl(var(--muted-foreground))] leading-relaxed">
        Submit computation jobs, monitor execution, view logs, and retrieve
        results. Supports Python and C++ tools with a clean, extensible API.
      </p>

      <div className="mt-8 flex gap-3">
        <Link
          href="/dashboard"
          className="inline-flex items-center gap-2 rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600 transition-colors"
        >
          Open Dashboard <ArrowRight className="h-3.5 w-3.5" />
        </Link>
        <Link
          href="/jobs/new"
          className="inline-flex items-center gap-2 rounded-md border border-[hsl(var(--border))] px-4 py-2 text-sm font-medium hover:border-accent-400 transition-colors"
        >
          Submit a Job
        </Link>
      </div>

      <div className="mt-16 space-y-px">
        {MODULES.map(({ href, label, desc, icon: Icon }) => (
          <Link
            key={href}
            href={href}
            className="group flex items-center justify-between py-4 border-b border-[hsl(var(--border))] hover:border-accent-400 transition-colors"
          >
            <div className="flex items-center gap-3">
              <Icon className="h-4 w-4 text-[hsl(var(--muted-foreground))] group-hover:text-accent-500 transition-colors" />
              <div>
                <span className="text-sm font-medium group-hover:text-accent-500 transition-colors">
                  {label}
                </span>
                <span className="ml-3 text-sm text-[hsl(var(--muted-foreground))]">
                  {desc}
                </span>
              </div>
            </div>
            <span className="text-[hsl(var(--muted-foreground))] group-hover:text-accent-500 transition-colors text-sm">
              →
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
