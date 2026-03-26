"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useTools } from "@/hooks/use-tools";
import { useSubmitJob } from "@/hooks/use-jobs";
import type { Tool, PageResponse, Job } from "@/types";

export default function NewJobPage() {
  const router = useRouter();
  const { data } = useTools();
  const submitMut = useSubmitJob();
  const [toolSlug, setToolSlug] = useState("");
  const [inputJson, setInputJson] = useState("{}");

  const tools = (data as PageResponse<Tool>)?.items || [];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const result = await submitMut.mutateAsync({
        tool_slug: toolSlug,
        input_json: JSON.parse(inputJson),
      });
      const job = result as Job;
      router.push(`/jobs/${job.public_id}`);
    } catch {
      // error handled by mutation
    }
  };

  return (
    <div className="max-w-lg space-y-6">
      <div className="flex items-center gap-3">
        <Link href="/jobs" className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500">← Jobs</Link>
        <h1 className="text-2xl font-bold">Submit Job</h1>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-sm font-medium mb-1">Tool</label>
          <select
            value={toolSlug}
            onChange={(e) => setToolSlug(e.target.value)}
            className="w-full rounded-md border border-[hsl(var(--border))] bg-[hsl(var(--card))] px-3 py-2 text-sm"
            required
          >
            <option value="">Select a tool…</option>
            {tools.map((t: Tool) => (
              <option key={t.slug} value={t.slug}>{t.name}</option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">Input (JSON)</label>
          <textarea
            value={inputJson}
            onChange={(e) => setInputJson(e.target.value)}
            rows={6}
            className="w-full rounded-md border border-[hsl(var(--border))] bg-[hsl(var(--card))] px-3 py-2 font-mono text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={submitMut.isPending || !toolSlug}
          className="rounded-md bg-accent-500 px-4 py-2 text-sm font-medium text-white hover:bg-accent-600 disabled:opacity-50 transition-colors"
        >
          {submitMut.isPending ? "Submitting…" : "Submit Job"}
        </button>
        {submitMut.isError && (
          <p className="text-sm text-red-500">{(submitMut.error as Error).message}</p>
        )}
      </form>
    </div>
  );
}
