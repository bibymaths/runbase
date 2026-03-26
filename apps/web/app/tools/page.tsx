"use client";

import Link from "next/link";
import { useTools } from "@/hooks/use-tools";
import type { Tool, PageResponse } from "@/types";

export default function ToolsPage() {
  const { data, isLoading, error } = useTools();
  const page = data as PageResponse<Tool> | undefined;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold tracking-tight">Tools</h1>

      {isLoading && <p className="text-sm text-[hsl(var(--muted-foreground))]">Loading…</p>}
      {error && <p className="text-sm text-red-500">Error: {(error as Error).message}</p>}

      {page && page.items.length === 0 && (
        <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-12 text-center">
          <p className="text-[hsl(var(--muted-foreground))]">No tools registered yet.</p>
        </div>
      )}

      {page && page.items.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {page.items.map((t: Tool) => (
            <Link
              key={t.slug}
              href={`/tools/${t.slug}`}
              className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5 hover:border-accent-400 transition-colors"
            >
              <h2 className="font-semibold">{t.name}</h2>
              <p className="mt-1 text-xs text-[hsl(var(--muted-foreground))]">{t.description || "No description"}</p>
              <div className="mt-3 flex gap-2">
                <span className="inline-block rounded-full bg-accent-100 dark:bg-accent-900 px-2 py-0.5 text-xs font-medium text-accent-700 dark:text-accent-300">
                  {t.runtime_type}
                </span>
                <span className="inline-block rounded-full bg-[hsl(var(--muted))] px-2 py-0.5 text-xs font-medium text-[hsl(var(--muted-foreground))]">
                  {t.install_mode}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
