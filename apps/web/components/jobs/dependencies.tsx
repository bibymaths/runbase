"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { StatusBadge } from "@/components/ui/status-badge";
import { api } from "@/lib/api";
import type { Job } from "@/types";

interface Dependencies {
  depends_on: { alias: string; job: Job }[];
  needed_by: Job[];
}

function JobLink({ job, alias }: { job: Job; alias?: string }) {
  return (
    <li className="flex items-center gap-2">
      <Link href={`/jobs/${job.public_id}`} className="font-mono text-sm text-accent-500 hover:underline">
        {job.public_id}
      </Link>
      {alias && alias !== job.public_id ? (
        <span className="text-xs text-[hsl(var(--muted-foreground))]">as inputs/{alias}/</span>
      ) : null}
      <StatusBadge status={job.status} />
    </li>
  );
}

/** What a job waits for (its outputs arrive in inputs/<alias>/) and what waits for it. */
export function JobDependencies({ publicId }: { publicId: string }) {
  const { data } = useQuery({
    queryKey: ["job-dependencies", publicId],
    queryFn: () => api.getJobDependencies(publicId) as Promise<Dependencies>,
    refetchInterval: 5_000,
  });
  if (!data || (data.depends_on.length === 0 && data.needed_by.length === 0)) return null;
  return (
    <div className="grid gap-4 rounded-lg border border-[hsl(var(--border))] p-4 sm:grid-cols-2">
      <div>
        <p className="mb-2 text-sm font-medium">Waits for</p>
        {data.depends_on.length ? (
          <ul className="space-y-1.5">
            {data.depends_on.map((d) => <JobLink key={d.job.id} job={d.job} alias={d.alias} />)}
          </ul>
        ) : (
          <p className="text-sm text-[hsl(var(--muted-foreground))]">Nothing: it runs first.</p>
        )}
      </div>
      <div>
        <p className="mb-2 text-sm font-medium">Then</p>
        {data.needed_by.length ? (
          <ul className="space-y-1.5">
            {data.needed_by.map((j) => <JobLink key={j.id} job={j} />)}
          </ul>
        ) : (
          <p className="text-sm text-[hsl(var(--muted-foreground))]">No job waits for this one.</p>
        )}
      </div>
    </div>
  );
}
