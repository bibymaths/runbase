"use client";

import Link from "next/link";
import { useJobs } from "@/hooks/use-jobs";
import type { Job, PageResponse } from "@/types";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  queued: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200",
  running: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
  succeeded: "bg-accent-100 text-accent-800 dark:bg-accent-900 dark:text-accent-200",
  failed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
  cancelled: "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
  timed_out: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200",
};

export default function JobsPage() {
  const { data, isLoading, error } = useJobs();
  const page = data as PageResponse<Job> | undefined;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold tracking-tight">Jobs</h1>
        <Link
          href="/jobs/new"
          className="rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600 transition-colors"
        >
          New Job
        </Link>
      </div>

      {isLoading && <p className="text-sm text-[hsl(var(--muted-foreground))]">Loading…</p>}
      {error && <p className="text-sm text-red-500">Error: {(error as Error).message}</p>}

      {page && page.items.length === 0 && (
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-12 text-center">
          <p className="text-[hsl(var(--muted-foreground))]">No jobs yet.</p>
          <Link href="/jobs/new" className="mt-2 inline-block text-sm text-accent-500 hover:underline">
            Submit your first job →
          </Link>
        </div>
      )}

      {page && page.items.length > 0 && (
        <div className="overflow-hidden rounded-lg border border-[hsl(var(--border))]">
          <table className="w-full text-sm">
            <thead className="bg-[hsl(var(--muted))]">
              <tr>
                <th className="px-4 py-3 text-left font-medium">ID</th>
                <th className="px-4 py-3 text-left font-medium">Status</th>
                <th className="px-4 py-3 text-left font-medium">Tool</th>
                <th className="px-4 py-3 text-left font-medium">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[hsl(var(--border))]">
              {page.items.map((job: Job) => (
                <tr key={job.id} className="hover:bg-[hsl(var(--muted))] transition-colors">
                  <td className="px-4 py-3">
                    <Link href={`/jobs/${job.public_id}`} className="font-mono text-accent-500 hover:underline">
                      {job.public_id}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_COLORS[job.status] || ""}`}>
                      {job.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-[hsl(var(--muted-foreground))]">{job.tool_id}</td>
                  <td className="px-4 py-3 text-[hsl(var(--muted-foreground))]">{new Date(job.created_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
