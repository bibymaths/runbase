"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useTool } from "@/hooks/use-tools";
import type { Tool } from "@/types";

export default function ToolDetailPage() {
  const params = useParams();
  const slug = params.slug as string;
  const { data, isLoading } = useTool(slug);
  const tool = data as Tool | undefined;

  if (isLoading) return <p className="text-sm text-[hsl(var(--muted-foreground))]">Loading…</p>;
  if (!tool) return <p className="text-sm text-red-500">Tool not found.</p>;

  return (
    <div className="space-y-6 max-w-2xl">
      <div className="flex items-center gap-3">
        <Link href="/tools" className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500">← Tools</Link>
        <h1 className="text-2xl font-bold">{tool.name}</h1>
      </div>

      <p className="text-[hsl(var(--muted-foreground))]">{tool.description || "No description."}</p>

      <div className="grid gap-4 sm:grid-cols-2">
        {[
          ["Runtime", tool.runtime_type],
          ["Install Mode", tool.install_mode],
          ["Version", tool.version || "—"],
          ["Active", tool.is_active ? "Yes" : "No"],
        ].map(([label, val]) => (
          <div key={String(label)} className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
            <p className="text-xs text-[hsl(var(--muted-foreground))]">{String(label)}</p>
            <p className="mt-1 text-sm font-medium">{String(val)}</p>
          </div>
        ))}
      </div>

      <Link
        href={`/jobs/new?tool=${tool.slug}`}
        className="inline-block rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600"
      >
        Run this tool →
      </Link>
    </div>
  );
}
