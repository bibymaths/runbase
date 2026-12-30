"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button, Card } from "@runbase/ui";
import { inputClass } from "@/components/admin/admin-shell";
import { useTools } from "@/hooks/use-tools";
import { api } from "@/lib/api";
import type { PageResponse, Sweep, Tool } from "@/types";

function parse(text: string): { value?: Record<string, unknown>; error?: string } {
  if (!text.trim()) return { value: {} };
  try {
    const value = JSON.parse(text);
    if (typeof value !== "object" || value === null || Array.isArray(value)) {
      return { error: "Write an object: { \"name\": … }" };
    }
    return { value };
  } catch (err) {
    return { error: (err as Error).message };
  }
}

export default function NewSweepPage() {
  const router = useRouter();
  const { data } = useTools();
  const tools = (data as PageResponse<Tool> | undefined)?.items ?? [];
  const [tool, setTool] = useState("");
  const [name, setName] = useState("");
  const [fixed, setFixed] = useState("{}");
  const [grid, setGrid] = useState('{\n  "values": ["1,2,3", "4,5,6"],\n  "label": ["a", "b"]\n}');

  const fixedParsed = parse(fixed);
  const gridParsed = parse(grid);
  const size = useMemo<number>(() => {
    const g = gridParsed.value;
    if (!g) return 0;
    const axes = Object.values(g);
    if (axes.length === 0 || axes.some((v) => !Array.isArray(v) || v.length === 0)) return 0;
    return axes.reduce<number>((n, v) => n * (v as unknown[]).length, 1);
  }, [gridParsed.value]);

  const submit = useMutation({
    mutationFn: () =>
      api.createSweep({
        tool_slug: tool,
        name: name || null,
        inputs: fixedParsed.value,
        grid: gridParsed.value,
      }) as Promise<Sweep>,
    onSuccess: (sweep) => {
      toast.success(`Sweep started: ${sweep.total} jobs`);
      router.push(`/sweeps/${sweep.public_id}`);
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const ready = tool && !fixedParsed.error && !gridParsed.error && size > 0;
  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Start a sweep</h1>
        <p className="mt-1 text-sm text-[hsl(var(--muted-foreground))]">
          Every job gets the fixed inputs, plus one value of each grid input: one job per
          combination. Each job&apos;s inputs are checked against the tool&apos;s schema first; if
          one fails, no job starts.
        </p>
      </div>
      <Card className="space-y-4 p-6">
        <label className="block space-y-1 text-sm">
          Tool
          <select className={inputClass} value={tool} onChange={(e) => setTool(e.target.value)}>
            <option value="">Choose a tool</option>
            {tools.map((t) => (
              <option key={t.slug} value={t.slug}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm">
          Name (optional)
          <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="block space-y-1 text-sm">
          Fixed inputs
          <textarea className={`${inputClass} font-mono text-xs`} rows={3} value={fixed}
            onChange={(e) => setFixed(e.target.value)} spellCheck={false} />
          {fixedParsed.error && <span className="text-xs text-rose-500">{fixedParsed.error}</span>}
        </label>
        <label className="block space-y-1 text-sm">
          Grid: each input and its values
          <textarea className={`${inputClass} font-mono text-xs`} rows={6} value={grid}
            onChange={(e) => setGrid(e.target.value)} spellCheck={false} />
          {gridParsed.error && <span className="text-xs text-rose-500">{gridParsed.error}</span>}
        </label>
        <div className="flex items-center gap-4">
          <Button onClick={() => submit.mutate()} disabled={!ready || submit.isPending}>
            {submit.isPending ? "Starting…" : `Start ${size} job${size === 1 ? "" : "s"}`}
          </Button>
          {!tool && (
            <span className="text-xs text-[hsl(var(--muted-foreground))]">Choose a tool first.</span>
          )}
        </div>
      </Card>
    </div>
  );
}
