"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/status-badge";
import { toast } from "sonner";
import type { JobStatus, PageResponse, Job } from "@/types";
import {
  Activity,
  Cpu,
  AlertCircle,
  RefreshCw,
  RotateCcw,
  Clock,
} from "lucide-react";

function StatCard({
  label,
  value,
  icon: Icon,
  loading,
  accent,
}: {
  label: string;
  value: string | number;
  icon: React.ElementType;
  loading?: boolean;
  accent?: boolean;
}) {
  return (
    <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5">
      <div className="flex items-center justify-between mb-3">
        <p className="text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase tracking-wider">
          {label}
        </p>
        <Icon
          className={`h-4 w-4 ${accent ? "text-accent-500" : "text-[hsl(var(--muted-foreground))]"}`}
        />
      </div>
      {loading ? (
        <Skeleton className="h-7 w-16" />
      ) : (
        <p
          className={`text-2xl font-semibold tabular-nums ${accent ? "text-accent-500" : ""}`}
        >
          {value}
        </p>
      )}
    </div>
  );
}

export default function AdminPage() {
  const qc = useQueryClient();
  const { data: health, isLoading: healthLoading, refetch: refetchHealth } = useQuery({
    queryKey: ["admin-health"],
    queryFn: api.getAdminHealth,
    retry: false,
  });
  const { data: queue, isLoading: queueLoading } = useQuery({
    queryKey: ["queue-depth"],
    queryFn: api.getQueueDepth,
    refetchInterval: 15_000,
    retry: false,
  });
  const { data: failedJobs, isLoading: failedLoading } = useQuery({
    queryKey: ["failed-jobs"],
    queryFn: () => api.getJobs({ status: "failed", per_page: "10" }),
    retry: false,
  });

  const requeueMut = useMutation({
    mutationFn: api.requeueFailedJobs,
    onSuccess: () => {
      toast.success("Failed jobs requeued");
      qc.invalidateQueries({ queryKey: ["failed-jobs"] });
      qc.invalidateQueries({ queryKey: ["queue-depth"] });
    },
    onError: (error: unknown) => {
      const message =
        error instanceof Error && error.message.trim().length > 0
          ? error.message
          : "Failed to requeue jobs";
      toast.error(message);
    },
  });

  const h = health as Record<string, string> | undefined;
  const q = queue as Record<string, number> | undefined;
  const failed = failedJobs as PageResponse<Job> | undefined;

  return (
    <div className="space-y-10">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-accent-500">
            Operations
          </p>
          <h1 className="mt-2 text-2xl font-bold tracking-tight">Admin</h1>
        </div>
        <button
          type="button"
          onClick={() => { refetchHealth(); qc.invalidateQueries({ queryKey: ["queue-depth"] }); }}
          className="inline-flex items-center gap-1.5 rounded-md border border-[hsl(var(--border))] px-3 py-1.5 text-xs hover:border-accent-400 transition-colors"
        >
          <RefreshCw className="h-3 w-3" />
          Refresh
        </button>
      </div>

      {/* Stats */}
      <div className="grid gap-4 sm:grid-cols-4">
        <StatCard
          label="System Status"
          value={h?.status ?? "—"}
          icon={Activity}
          loading={healthLoading}
          accent={h?.status === "ok"}
        />
        <StatCard
          label="Pending"
          value={q?.pending ?? "—"}
          icon={Clock}
          loading={queueLoading}
        />
        <StatCard
          label="Running"
          value={q?.running ?? "—"}
          icon={Cpu}
          loading={queueLoading}
        />
        <StatCard
          label="Failed (queue)"
          value={failed?.meta.total ?? "—"}
          icon={AlertCircle}
          loading={failedLoading}
        />
      </div>

      {/* Failed jobs */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
            Recent Failures
          </h2>
          {(failed?.meta.total ?? 0) > 0 && (
            <button
              type="button"
              disabled={requeueMut.isPending}
              onClick={() => requeueMut.mutate()}
              className="inline-flex items-center gap-1.5 rounded-md bg-accent-500 px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-600 disabled:opacity-50 transition-colors"
            >
              <RotateCcw className="h-3 w-3" />
              Requeue All
            </button>
          )}
        </div>

        {failedLoading && (
          <div className="space-y-2">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-14 w-full rounded-lg" />
            ))}
          </div>
        )}

        {!failedLoading && (failed?.items.length ?? 0) === 0 && (
          <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-10 text-center">
            <Activity className="mx-auto mb-2 h-6 w-6 text-[hsl(var(--muted-foreground))]" />
            <p className="text-sm text-[hsl(var(--muted-foreground))]">
              No failed jobs.
            </p>
          </div>
        )}

        {!failedLoading && (failed?.items.length ?? 0) > 0 && (
          <div className="overflow-hidden rounded-lg border border-[hsl(var(--border))]">
            <table className="w-full text-sm">
              <thead className="bg-[hsl(var(--muted))]">
                <tr>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase">
                    Job ID
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase">
                    Status
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase hidden sm:table-cell">
                    Reason
                  </th>
                  <th className="px-4 py-3 text-left text-xs font-medium text-[hsl(var(--muted-foreground))] uppercase hidden md:table-cell">
                    Finished
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[hsl(var(--border))]">
                {failed?.items.map((job) => (
                  <tr
                    key={job.id}
                    className="hover:bg-[hsl(var(--muted))] transition-colors"
                  >
                    <td className="px-4 py-3 font-mono text-xs text-accent-500">
                      {job.public_id}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={job.status as JobStatus} />
                    </td>
                    <td className="px-4 py-3 text-xs text-[hsl(var(--muted-foreground))] max-w-xs truncate hidden sm:table-cell">
                      {job.failure_reason ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-xs text-[hsl(var(--muted-foreground))] hidden md:table-cell">
                      {job.finished_at
                        ? new Date(job.finished_at).toLocaleString()
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
