"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { Job, PageResponse } from "@/types";
import {
  Activity,
  Cpu,
  CheckCircle2,
  XCircle,
  Clock,
  ArrowRight,
} from "lucide-react";

function StatCard({
  label,
  value,
  icon: Icon,
  accent,
}: {
  label: string;
  value: string | number;
  icon: React.ElementType;
  accent?: boolean;
}) {
  return (
    <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5">
      <div className="flex items-center justify-between">
        <p className="text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider">
          {label}
        </p>
        <Icon
          className={`h-4 w-4 ${accent ? "text-accent-500" : "text-[hsl(var(--muted-foreground))]"}`}
        />
      </div>
      <p
        className={`mt-3 text-2xl font-semibold tabular-nums ${accent ? "text-accent-500" : ""}`}
      >
        {value}
      </p>
    </div>
  );
}

export default function DashboardPage() {
  const { data: jobsData, isLoading } = useQuery({
    queryKey: ["jobs", { per_page: "10" }],
    queryFn: () => api.getJobs({ per_page: "10" }),
  });
  const { data: healthData } = useQuery({
    queryKey: ["admin-health"],
    queryFn: api.getAdminHealth,
    retry: false,
  });
  const { data: queueData } = useQuery({
    queryKey: ["queue-depth"],
    queryFn: api.getQueueDepth,
    retry: false,
  });

  const page = jobsData as PageResponse<Job> | undefined;
  const jobs = page?.items ?? [];
  const health = healthData as Record<string, string> | undefined;
  const queue = queueData as Record<string, number> | undefined;

  const succeeded = jobs.filter((j) => j.status === "succeeded").length;
  const failed = jobs.filter((j) => j.status === "failed").length;
  const running = jobs.filter((j) => j.status === "running").length;

  return (
    <div className="space-y-10">
      <div>
        <p className="text-xs font-medium uppercase tracking-widest text-accent-500">
          Overview
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight">Dashboard</h1>
        <p className="mt-2 text-sm text-[hsl(var(--muted-foreground))]">
          System status and recent activity.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="System"
          value={health?.status ?? "—"}
          icon={Activity}
          accent={health?.status === "ok"}
        />
        <StatCard
          label="Running"
          value={queue?.running ?? running}
          icon={Cpu}
        />
        <StatCard
          label="Succeeded (recent)"
          value={succeeded}
          icon={CheckCircle2}
          accent
        />
        <StatCard label="Failed (recent)" value={failed} icon={XCircle} />
      </div>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
            Recent Jobs
          </h2>
          <Link
            href="/jobs"
            className="inline-flex items-center gap-1 text-xs text-accent-500 hover:underline"
          >
            View all <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {isLoading ? (
          <div className="space-y-2">
            {Array.from({ length: 5 }).map((_, i) => (
              <div
                key={i}
                className="flex items-center gap-4 rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4"
              >
                <Skeleton className="h-4 w-32" />
                <Skeleton className="h-5 w-16 rounded-full" />
                <Skeleton className="h-4 w-20 ml-auto" />
              </div>
            ))}
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-10 text-center">
            <Clock className="mx-auto mb-3 h-8 w-8 text-[hsl(var(--muted-foreground))]" />
            <p className="text-sm text-[hsl(var(--muted-foreground))]">
              No jobs yet.
            </p>
            <Link
              href="/jobs/new"
              className="mt-2 inline-block text-sm text-accent-500 hover:underline"
            >
              Submit your first job →
            </Link>
          </div>
        ) : (
          <div className="overflow-hidden rounded-lg border border-[hsl(var(--border))]">
            <table className="w-full text-sm">
              <thead className="bg-[hsl(var(--muted))]">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))]">
                    Job ID
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))]">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] hidden sm:table-cell">
                    Created
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[hsl(var(--border))]">
                {jobs.slice(0, 8).map((job) => (
                  <tr
                    key={job.id}
                    className="hover:bg-[hsl(var(--muted))] transition-colors"
                  >
                    <td className="px-4 py-3">
                      <Link
                        href={`/jobs/${job.public_id}`}
                        className="font-mono text-xs text-accent-500 hover:underline"
                      >
                        {job.public_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={job.status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-[hsl(var(--muted-foreground))] hidden sm:table-cell">
                      {new Date(job.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        <Link
          href="/jobs/new"
          className="group rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-6 hover:border-accent-400 transition-colors"
        >
          <h3 className="font-semibold group-hover:text-accent-500 transition-colors">
            Submit a Job
          </h3>
          <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
            Run a tool against your inputs.
          </p>
        </Link>
        <Link
          href="/tools"
          className="group rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-6 hover:border-accent-400 transition-colors"
        >
          <h3 className="font-semibold group-hover:text-accent-500 transition-colors">
            Browse Tools
          </h3>
          <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
            Explore available computation tools.
          </p>
        </Link>
      </section>
    </div>
  );
}
