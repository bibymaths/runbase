"use client";

import Link from "next/link";
import { useState } from "react";
import { useTools } from "@/hooks/use-tools";
import { SkeletonCard } from "@/components/ui/skeleton";
import type { Tool, PageResponse } from "@/types";
import { Search, Package2, Wrench } from "lucide-react";

export default function ToolsPage() {
  const [page] = useState(1);
  const [search, setSearch] = useState("");
  const { data, isLoading, error } = useTools(page);
  const resp = data as PageResponse<Tool> | undefined;
  const allTools = resp?.items ?? [];
  const tools = search
    ? allTools.filter(
        (t) =>
          t.name.toLowerCase().includes(search.toLowerCase()) ||
          (t.description ?? "").toLowerCase().includes(search.toLowerCase())
      )
    : allTools;

  return (
    <div className="space-y-8">
      <div>
        <p className="text-xs font-medium uppercase tracking-widest text-accent-500">
          Catalog
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">Tools</h1>
        <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
          Browse and run available computation tools.
        </p>
      </div>

      {/* Search */}
      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[hsl(var(--muted-foreground))]" />
        <input
          type="text"
          placeholder="Search tools…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full rounded-md border border-[hsl(var(--border))] bg-[hsl(var(--card))] py-2 pl-9 pr-3 text-sm focus:outline-none focus:ring-1 focus:ring-accent-500 focus:border-accent-500"
        />
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 p-4">
          <p className="text-sm text-red-700 dark:text-red-300">
            Failed to load tools: {(error as Error).message}
          </p>
        </div>
      )}

      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      )}

      {!isLoading && tools.length === 0 && (
        <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-16 text-center">
          <Wrench className="mx-auto mb-3 h-8 w-8 text-[hsl(var(--muted-foreground))]" />
          <p className="text-[hsl(var(--muted-foreground))]">
            {search ? "No tools match your search." : "No tools registered yet."}
          </p>
        </div>
      )}

      {!isLoading && tools.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {tools.map((t: Tool) => (
            <Link
              key={t.slug}
              href={`/tools/${t.slug}`}
              className="group rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-5 hover:border-accent-400 transition-colors"
            >
              <div className="flex items-start justify-between">
                <Package2 className="h-5 w-5 text-accent-500 shrink-0" />
                {!t.is_active && (
                  <span className="text-xs text-[hsl(var(--muted-foreground))] bg-[hsl(var(--muted))] px-1.5 py-0.5 rounded">
                    inactive
                  </span>
                )}
              </div>
              <h2 className="mt-3 font-semibold group-hover:text-accent-500 transition-colors">
                {t.name}
              </h2>
              <p className="mt-1 text-xs text-[hsl(var(--muted-foreground))] line-clamp-2">
                {t.description || "No description"}
              </p>
              <div className="mt-4 flex gap-2">
                <span className="inline-block rounded-full bg-accent-100 dark:bg-accent-900/40 px-2 py-0.5 text-xs font-medium text-accent-700 dark:text-accent-300">
                  {t.runtime_type}
                </span>
                <span className="inline-block rounded-full bg-[hsl(var(--muted))] px-2 py-0.5 text-xs font-medium text-[hsl(var(--muted-foreground))]">
                  {t.install_mode}
                </span>
                {t.version && (
                  <span className="inline-block rounded-full bg-[hsl(var(--muted))] px-2 py-0.5 text-xs font-medium text-[hsl(var(--muted-foreground))]">
                    v{t.version}
                  </span>
                )}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
