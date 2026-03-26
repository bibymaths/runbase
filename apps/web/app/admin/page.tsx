"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";

export default function AdminPage() {
  const { data: health } = useQuery({ queryKey: ["admin-health"], queryFn: api.getAdminHealth });
  const { data: queue } = useQuery({ queryKey: ["queue-depth"], queryFn: api.getQueueDepth });

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold tracking-tight">Admin</h1>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5">
          <p className="text-xs text-[hsl(var(--muted-foreground))]">System Status</p>
          <p className="mt-2 text-lg font-semibold text-accent-500">
            {(health as Record<string, string>)?.status || "—"}
          </p>
        </div>
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5">
          <p className="text-xs text-[hsl(var(--muted-foreground))]">Pending Jobs</p>
          <p className="mt-2 text-lg font-semibold">
            {(queue as Record<string, number>)?.pending ?? "—"}
          </p>
        </div>
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5">
          <p className="text-xs text-[hsl(var(--muted-foreground))]">Running Jobs</p>
          <p className="mt-2 text-lg font-semibold">
            {(queue as Record<string, number>)?.running ?? "—"}
          </p>
        </div>
      </div>
    </div>
  );
}
