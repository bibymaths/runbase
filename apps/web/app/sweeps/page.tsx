"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Card } from "@runbase/ui";
import { SweepProgress } from "@/components/sweeps/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { PageResponse, Sweep } from "@/types";

export default function SweepsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["sweeps"],
    queryFn: () => api.getSweeps() as Promise<PageResponse<Sweep>>,
    refetchInterval: 10_000,
  });
  const sweeps = data?.items ?? [];
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Sweeps</h1>
          <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
            One tool over a grid of inputs, run as a group of jobs.
          </p>
        </div>
        <Link
          href="/sweeps/new"
          className="inline-flex items-center rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600"
        >
          Start a sweep
        </Link>
      </div>
      {isLoading ? (
        <Skeleton className="h-24 w-full" />
      ) : sweeps.length === 0 ? (
        <p className="rounded-lg border border-dashed border-[hsl(var(--border))] p-10 text-center text-sm text-[hsl(var(--muted-foreground))]">
          No sweeps yet. Start one to run a tool over every combination of its inputs.
        </p>
      ) : (
        <div className="space-y-3">
          {sweeps.map((s) => (
            <Card key={s.id} className="p-4">
              <Link href={`/sweeps/${s.public_id}`} className="block space-y-3">
                <div className="flex justify-between gap-4">
                  <span className="font-medium hover:text-accent-500">
                    {s.name || `Sweep ${s.public_id}`}
                  </span>
                  <span className="text-sm text-[hsl(var(--muted-foreground))]">
                    {s.tool_slug}, {s.total} jobs
                  </span>
                </div>
                <SweepProgress sweep={s} />
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
