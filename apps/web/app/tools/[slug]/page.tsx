"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useTool } from "@/hooks/use-tools";
import { Skeleton } from "@/components/ui/skeleton";
import type { Tool } from "@/types";
import { Play, AlertTriangle, Package2 } from "lucide-react";

function MetaRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-[hsl(var(--border))] last:border-0">
      <span className="text-sm text-[hsl(var(--muted-foreground))]">{label}</span>
      <span className="text-sm font-medium">{value}</span>
    </div>
  );
}

export default function ToolDetailPage() {
  const params = useParams();
  const slug = params.slug as string;
  const { data, isLoading, error } = useTool(slug);
  const tool = data as Tool | undefined;

  if (isLoading) {
    return (
      <div className="max-w-2xl space-y-6">
        <div className="flex items-center gap-3">
          <Skeleton className="h-4 w-12" />
          <Skeleton className="h-7 w-48" />
        </div>
        <Skeleton className="h-4 w-full" />
        <Skeleton className="h-4 w-3/4" />
        <div className="space-y-3 mt-6">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !tool) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 p-6 text-center max-w-md">
        <AlertTriangle className="mx-auto mb-2 h-6 w-6 text-red-500" />
        <p className="text-sm text-red-700 dark:text-red-300">Tool not found.</p>
        <Link
          href="/tools"
          className="mt-2 inline-block text-sm text-accent-500 hover:underline"
        >
          ← Back to Tools
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-8 max-w-2xl">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <div className="flex items-center gap-3">
            <Link
              href="/tools"
              className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500 transition-colors"
            >
              ← Tools
            </Link>
          </div>
          <div className="mt-3 flex items-center gap-3">
            <Package2 className="h-6 w-6 text-accent-500" />
            <h1 className="text-2xl font-bold">{tool.name}</h1>
            {!tool.is_active && (
              <span className="rounded-full bg-[hsl(var(--muted))] px-2.5 py-0.5 text-xs font-medium text-[hsl(var(--muted-foreground))]">
                inactive
              </span>
            )}
          </div>
          {tool.description && (
            <p className="mt-2 text-[hsl(var(--muted-foreground))] text-sm leading-relaxed">
              {tool.description}
            </p>
          )}
        </div>
      </div>

      {/* Metadata */}
      <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] px-4 divide-y divide-[hsl(var(--border))]">
        <MetaRow label="Slug" value={tool.slug} />
        <MetaRow label="Runtime" value={tool.runtime_type} />
        <MetaRow label="Install Mode" value={tool.install_mode} />
        <MetaRow label="Version" value={tool.version || "—"} />
        <MetaRow label="Active" value={tool.is_active ? "Yes" : "No"} />
        <MetaRow
          label="Created"
          value={new Date(tool.created_at).toLocaleString()}
        />
      </div>

      {/* Input schema */}
      {tool.input_schema_json && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
            Input Schema
          </h2>
          <pre className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--muted))] p-4 text-xs overflow-x-auto">
            {JSON.stringify(tool.input_schema_json, null, 2)}
          </pre>
        </section>
      )}

      {/* CTA */}
      <Link
        href={`/jobs/new?tool=${tool.slug}`}
        className="inline-flex items-center gap-2 rounded-md bg-accent-500 px-5 py-2.5 text-sm font-medium text-white hover:bg-accent-600 transition-colors"
      >
        <Play className="h-3.5 w-3.5" />
        Run this tool
      </Link>
    </div>
  );
}
