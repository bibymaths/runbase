import Link from "next/link";
import { RunTrace } from "@/components/brand/run-trace";
import { projectName } from "@/lib/project";

const FACTS = [
  {
    term: "Runs where you already are",
    detail:
      "A SQLite file and no Docker by default. Jobs run on this machine's workers or on a SLURM cluster.",
  },
  {
    term: "Every run on record",
    detail:
      "Logs as they arrive, outputs with their checksums, the environment's lock file, and who did what.",
  },
  {
    term: "Grows without forking",
    detail:
      "Run scripts inside pixi or uv environments, and add hooks that act on finished jobs.",
  },
];

export default function HomePage() {
  return (
    <div className="max-w-3xl">
      <h1 className="mt-4 max-w-[16ch] text-5xl font-bold leading-[1.05] tracking-tight sm:text-6xl">
        Run your tools as tracked jobs.
      </h1>
      <p className="mt-6 max-w-[60ch] text-lg leading-relaxed text-[hsl(var(--muted-foreground))]">
        {projectName} queues each run, executes it here or on your cluster, and keeps its
        logs, its outputs and the exact environment it ran in.
      </p>

      <div className="mt-8 flex flex-wrap gap-3">
        <Link
          href="/jobs/new"
          className="inline-flex items-center rounded-md bg-accent-500 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-accent-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-500 focus-visible:ring-offset-2"
        >
          Submit a job
        </Link>
        <Link
          href="/tools"
          className="inline-flex items-center rounded-md border border-[hsl(var(--border))] px-5 py-2.5 text-sm font-medium transition-colors hover:border-accent-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent-500"
        >
          Browse tools
        </Link>
      </div>

      <div className="mt-16 text-[hsl(var(--foreground))]">
        <RunTrace />
      </div>

      <dl className="mt-14 grid gap-8 border-t border-[hsl(var(--border))] pt-10 sm:grid-cols-3">
        {FACTS.map(({ term, detail }) => (
          <div key={term}>
            <dt className="font-medium">{term}</dt>
            <dd className="mt-2 text-sm leading-relaxed text-[hsl(var(--muted-foreground))]">
              {detail}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
