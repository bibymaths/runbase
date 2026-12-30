"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button, Card } from "@runbase/ui";
import { SweepProgress } from "@/components/sweeps/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusBadge } from "@/components/ui/status-badge";
import { api } from "@/lib/api";
import type { SweepDetail } from "@/types";

export default function SweepPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const { data: sweep, isLoading } = useQuery({
    queryKey: ["sweep", id],
    queryFn: () => api.getSweep(id) as Promise<SweepDetail>,
    refetchInterval: 5_000,
  });
  const refresh = () => qc.invalidateQueries({ queryKey: ["sweep", id] });
  const cancel = useMutation({
    mutationFn: () => api.cancelSweep(id) as Promise<{ cancelled: number }>,
    onSuccess: (r) => { toast.success(`Cancelled ${r.cancelled} job(s)`); refresh(); },
    onError: (err: Error) => toast.error(err.message),
  });
  const retry = useMutation({
    mutationFn: () => api.retrySweep(id) as Promise<{ retried: number }>,
    onSuccess: (r) => { toast.success(`Retried ${r.retried} job(s)`); refresh(); },
    onError: (err: Error) => toast.error(err.message),
  });

  if (isLoading || !sweep) return <Skeleton className="h-60 w-full" />;
  const waiting = (sweep.counts.pending ?? 0) + (sweep.counts.queued ?? 0) + (sweep.counts.running ?? 0);
  const retryable = (sweep.counts.failed ?? 0) + (sweep.counts.cancelled ?? 0) + (sweep.counts.timed_out ?? 0);

  return (
    <div className="space-y-8">
      <div className="space-y-4">
        <Link href="/sweeps" className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500">
          Sweeps
        </Link>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">
              {sweep.name || `Sweep ${sweep.public_id}`}
            </h1>
            <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
              {sweep.total} jobs of {sweep.tool_slug}
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" disabled={!waiting || cancel.isPending}
              onClick={() => cancel.mutate()}>
              Cancel {waiting || ""} waiting
            </Button>
            <Button disabled={!retryable || retry.isPending} onClick={() => retry.mutate()}>
              Retry {retryable || ""} failed
            </Button>
          </div>
        </div>
        <SweepProgress sweep={sweep} />
      </div>
      {sweep.spec_json && (
        <Card className="p-4">
          <p className="mb-2 text-sm font-medium">What was asked for</p>
          <pre className="overflow-x-auto text-xs">{JSON.stringify(sweep.spec_json, null, 2)}</pre>
        </Card>
      )}
      <Card>
        <table className="w-full text-sm">
          <thead className="text-left text-xs text-[hsl(var(--muted-foreground))]">
            <tr><th className="p-3">Job</th><th className="p-3">Status</th><th className="p-3">Created</th></tr>
          </thead>
          <tbody>
            {sweep.jobs.map((job) => (
              <tr key={job.id} className="border-t border-[hsl(var(--border))]">
                <td className="p-3">
                  <Link href={`/jobs/${job.public_id}`} className="font-mono text-accent-500 hover:underline">
                    {job.public_id}
                  </Link>
                </td>
                <td className="p-3"><StatusBadge status={job.status} /></td>
                <td className="p-3 text-[hsl(var(--muted-foreground))]">
                  {new Date(job.created_at).toLocaleString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  );
}
