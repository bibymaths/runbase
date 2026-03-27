"use client";

import Link from "next/link";
import { useState } from "react";
import { useJobs } from "@/hooks/use-jobs";
import { StatusBadge } from "@/components/ui/status-badge";
import { SkeletonTable } from "@/components/ui/skeleton";
import type { Job, JobStatus, PageResponse } from "@/types";
import { Plus, Inbox } from "lucide-react";

const STATUS_FILTERS: { label: string; value: string }[] = [
  { label: "All", value: "" },
  { label: "Pending", value: "pending" },
  { label: "Queued", value: "queued" },
  { label: "Running", value: "running" },
  { label: "Succeeded", value: "succeeded" },
  { label: "Failed", value: "failed" },
  { label: "Cancelled", value: "cancelled" },
];

export default function JobsPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);

  const params: Record<string, string> = { page: String(page), per_page: "20" };
  if (statusFilter) params.status = statusFilter;

  const { data, isLoading, error } = useJobs(params);
  const resp = data as PageResponse<Job> | undefined;
  const jobs = resp?.items ?? [];
  const meta = resp?.meta;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Jobs</h1>
          {meta && (
            <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
              {meta.total.toLocaleString()} total
            </p>
          )}
        </div>
        <Link
          href="/jobs/new"
          className="inline-flex items-center gap-2 rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600 transition-colors"
        >
          <Plus className="h-3.5 w-3.5" />
          New Job
        </Link>
      </div>

      {/* Status filter */}
      <div className="flex flex-wrap gap-1.5">
        {STATUS_FILTERS.map(({ label, value }) => (
          <button
            key={value}
            type="button"
            onClick={() => { setStatusFilter(value); setPage(1); }}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
              statusFilter === value
                ? "bg-accent-500 text-white"
                : "bg-[hsl(var(--muted))] text-[hsl(var(--muted-foreground))] hover:bg-accent-100 dark:hover:bg-accent-900 hover:text-accent-700 dark:hover:text-accent-300"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-800 p-4">
          <p className="text-sm text-red-700 dark:text-red-300">
            Failed to load jobs: {(error as Error).message}
          </p>
        </div>
      )}

      {isLoading && <SkeletonTable rows={6} />}

      {!isLoading && !error && jobs.length === 0 && (
        <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-16 text-center">
          <Inbox className="mx-auto mb-4 h-10 w-10 text-[hsl(var(--muted-foreground))]" />
          <p className="text-[hsl(var(--muted-foreground))]">No jobs found.</p>
          <Link
            href="/jobs/new"
            className="mt-3 inline-block text-sm text-accent-500 hover:underline"
          >
            Submit your first job →
          </Link>
        </div>
      )}

      {!isLoading && jobs.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-[hsl(var(--border))]">
          <table className="w-full text-sm">
            <thead className="bg-[hsl(var(--muted))]">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider">
                  Job ID
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider">
                  Status
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider hidden sm:table-cell">
                  Tool
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider hidden md:table-cell">
                  Created
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[hsl(var(--border))]">
              {jobs.map((job: Job) => (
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
                    <StatusBadge status={job.status as JobStatus} />
                  </td>
                  <td className="px-4 py-3 text-[hsl(var(--muted-foreground))] hidden sm:table-cell">
                    {job.tool?.name ?? job.tool_id}
                  </td>
                  <td className="px-4 py-3 text-xs text-[hsl(var(--muted-foreground))] hidden md:table-cell">
                    {new Date(job.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {meta && meta.total_pages > 1 && (
        <div className="flex items-center justify-between text-xs text-[hsl(var(--muted-foreground))]">
          <span>
            Page {meta.page} of {meta.total_pages}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded-md px-3 py-1.5 border border-[hsl(var(--border))] disabled:opacity-40 hover:border-accent-400 transition-colors"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= meta.total_pages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-md px-3 py-1.5 border border-[hsl(var(--border))] disabled:opacity-40 hover:border-accent-400 transition-colors"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
