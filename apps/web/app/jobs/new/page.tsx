"use client";

import { useState, useEffect, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { useTools } from "@/hooks/use-tools";
import { useSubmitJob } from "@/hooks/use-jobs";
import type { Tool, PageResponse, Job } from "@/types";
import { toast } from "sonner";
import { Send, ChevronDown } from "lucide-react";

function NewJobForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { data } = useTools();
  const submitMut = useSubmitJob();
  const [toolSlug, setToolSlug] = useState(searchParams.get("tool") ?? "");
  const [inputJson, setInputJson] = useState("{}");
  const [jsonError, setJsonError] = useState("");

  const tools = (data as PageResponse<Tool>)?.items || [];

  useEffect(() => {
    const prefill = searchParams.get("tool");
    if (prefill) setToolSlug(prefill);
  }, [searchParams]);

  const selectedTool = tools.find((t) => t.slug === toolSlug);

  const validateJson = (val: string) => {
    try {
      JSON.parse(val);
      setJsonError("");
    } catch (err) {
      setJsonError(`Invalid JSON: ${(err as SyntaxError).message}`);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!toolSlug) {
      toast.error("Please select a tool");
      return;
    }
    try {
      JSON.parse(inputJson);
    } catch {
      toast.error("Input JSON is invalid");
      return;
    }
    try {
      const result = await submitMut.mutateAsync({
        tool_slug: toolSlug,
        input_json: JSON.parse(inputJson),
      });
      const job = result as Job;
      toast.success("Job submitted!");
      router.push(`/jobs/${job.public_id}`);
    } catch (err) {
      toast.error((err as Error).message ?? "Failed to submit job");
    }
  };

  return (
    <div className="max-w-lg space-y-8">
      <div className="flex items-center gap-3">
        <Link
          href="/jobs"
          className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500 transition-colors"
        >
          ← Jobs
        </Link>
        <h1 className="text-2xl font-bold">Submit Job</h1>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Tool selector */}
        <div className="space-y-2">
          <label className="block text-sm font-medium">
            Tool <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <select
              value={toolSlug}
              onChange={(e) => setToolSlug(e.target.value)}
              className="w-full appearance-none rounded-md border border-[hsl(var(--border))] bg-[hsl(var(--card))] px-3 py-2 text-sm focus:outline-none focus:ring-1 focus:ring-accent-500 focus:border-accent-500 pr-8"
              required
            >
              <option value="">Select a tool…</option>
              {tools.map((t: Tool) => (
                <option key={t.slug} value={t.slug}>
                  {t.name}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-2.5 top-2.5 h-4 w-4 text-[hsl(var(--muted-foreground))]" />
          </div>
          {selectedTool?.description && (
            <p className="text-xs text-[hsl(var(--muted-foreground))]">
              {selectedTool.description}
            </p>
          )}
        </div>

        {/* Input JSON */}
        <div className="space-y-2">
          <label className="block text-sm font-medium">Input JSON</label>
          {selectedTool?.input_schema_json && (
            <pre className="rounded-md bg-[hsl(var(--muted))] p-3 text-xs overflow-x-auto text-[hsl(var(--muted-foreground))]">
              {JSON.stringify(selectedTool.input_schema_json, null, 2)}
            </pre>
          )}
          <textarea
            value={inputJson}
            onChange={(e) => {
              setInputJson(e.target.value);
              validateJson(e.target.value);
            }}
            rows={8}
            spellCheck={false}
            className={`w-full rounded-md border bg-[hsl(var(--card))] px-3 py-2 font-mono text-xs focus:outline-none focus:ring-1 transition-colors ${
              jsonError
                ? "border-red-400 focus:ring-red-400"
                : "border-[hsl(var(--border))] focus:ring-accent-500 focus:border-accent-500"
            }`}
          />
          {jsonError && (
            <p className="text-xs text-red-500">{jsonError}</p>
          )}
        </div>

        <button
          type="submit"
          disabled={submitMut.isPending || !!jsonError}
          className="inline-flex items-center gap-2 rounded-md bg-accent-500 px-5 py-2.5 text-sm font-medium text-white hover:bg-accent-600 disabled:opacity-50 transition-colors"
        >
          <Send className="h-3.5 w-3.5" />
          {submitMut.isPending ? "Submitting…" : "Submit Job"}
        </button>
      </form>
    </div>
  );
}

export default function NewJobPage() {
  return (
    <Suspense>
      <NewJobForm />
    </Suspense>
  );
}
