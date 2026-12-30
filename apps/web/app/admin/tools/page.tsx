"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button, Card } from "@runbase/ui";
import { AdminShell, inputClass } from "@/components/admin/admin-shell";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";
import type { PageResponse, Tool } from "@/types";

const EXAMPLE = `{
  "slug": "my-tool",
  "name": "My tool",
  "runtime_type": "python",
  "install_mode": "pypi",
  "default_command_template": "python3 -c \\"print('hello \${name}')\\"",
  "input_schema_json": {
    "type": "object",
    "properties": { "name": { "type": "string" } },
    "required": ["name"]
  }
}`;

/** Paste a tool.json and register it (POST /tools). */
function RegisterTool() {
  const qc = useQueryClient();
  const [text, setText] = useState(EXAMPLE);
  const register = useMutation({
    mutationFn: () => api.createTool(JSON.parse(text)),
    onSuccess: () => {
      toast.success("Tool registered");
      qc.invalidateQueries({ queryKey: ["admin-tools"] });
    },
    onError: (err: Error) =>
      toast.error(err instanceof SyntaxError ? `Not valid JSON: ${err.message}` : err.message),
  });
  return (
    <Card className="p-6 space-y-3">
      <div>
        <h2 className="font-semibold">Register a tool</h2>
        <p className="text-sm text-[hsl(var(--muted-foreground))]">
          Paste a tool.json, as in tools/examples/. Commands run without a shell.
        </p>
      </div>
      <textarea
        aria-label="tool.json"
        value={text}
        onChange={(e) => setText(e.target.value)}
        rows={12}
        spellCheck={false}
        className={`${inputClass} font-mono text-xs`}
      />
      <Button onClick={() => register.mutate()} disabled={register.isPending}>
        {register.isPending ? "Registering…" : "Register"}
      </Button>
    </Card>
  );
}

/** Load the whole tool (GET /tools/{slug}), then edit it. */
function EditToolLoader({ slug, onDone }: { slug: string; onDone: () => void }) {
  const { data, isLoading } = useQuery({
    queryKey: ["tool", slug],
    queryFn: () => api.getTool(slug) as Promise<Tool & Record<string, unknown>>,
  });
  if (isLoading || !data) return <Skeleton className="m-4 h-32" />;
  return <EditTool tool={data} onDone={onDone} />;
}

/** Edit what PATCH /tools/{slug} can change. */
function EditTool({ tool, onDone }: { tool: Tool & Record<string, unknown>; onDone: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState(tool.name);
  const [description, setDescription] = useState(tool.description ?? "");
  const [version, setVersion] = useState(tool.version ?? "");
  const [template, setTemplate] = useState(String(tool.default_command_template ?? ""));
  const [schema, setSchema] = useState(
    tool.input_schema_json ? JSON.stringify(tool.input_schema_json, null, 2) : "",
  );
  const save = useMutation({
    mutationFn: () =>
      api.updateTool(tool.slug, {
        name,
        description: description || null,
        version: version || null,
        default_command_template: template || null,
        input_schema_json: schema.trim() ? JSON.parse(schema) : null,
      }),
    onSuccess: () => {
      toast.success("Saved");
      qc.invalidateQueries({ queryKey: ["admin-tools"] });
      qc.invalidateQueries({ queryKey: ["tool", tool.slug] });
      onDone();
    },
    onError: (err: Error) => toast.error(err.message),
  });
  return (
    <div className="grid gap-3 border-t border-[hsl(var(--border))] p-4 sm:grid-cols-2">
      <label className="text-xs space-y-1">
        Name <input className={inputClass} value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label className="text-xs space-y-1">
        Version
        <input className={inputClass} value={version} onChange={(e) => setVersion(e.target.value)} />
      </label>
      <label className="text-xs space-y-1 sm:col-span-2">
        Description
        <input
          className={inputClass}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
        />
      </label>
      <label className="text-xs space-y-1 sm:col-span-2">
        Command template
        <input
          className={`${inputClass} font-mono`}
          value={template}
          onChange={(e) => setTemplate(e.target.value)}
        />
      </label>
      <label className="text-xs space-y-1 sm:col-span-2">
        Input schema (JSON Schema)
        <textarea
          className={`${inputClass} font-mono text-xs`}
          rows={6}
          value={schema}
          onChange={(e) => setSchema(e.target.value)}
        />
      </label>
      <div className="flex gap-2 sm:col-span-2">
        <Button size="sm" onClick={() => save.mutate()} disabled={save.isPending}>
          Save
        </Button>
        <Button size="sm" variant="ghost" onClick={onDone}>
          Cancel
        </Button>
      </div>
    </div>
  );
}

export default function AdminToolsPage() {
  const qc = useQueryClient();
  const [editing, setEditing] = useState<string | null>(null);
  const { data, isLoading } = useQuery({
    queryKey: ["admin-tools"],
    queryFn: () => api.getAllTools() as Promise<PageResponse<Tool & Record<string, unknown>>>,
  });
  const toggle = useMutation({
    mutationFn: (tool: Tool) => api.updateTool(tool.slug, { is_active: !tool.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-tools"] }),
    onError: (err: Error) => toast.error(err.message),
  });

  return (
    <AdminShell title="Tools">
      <div className="space-y-8">
        <RegisterTool />
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[hsl(var(--muted-foreground))]">
            Registered tools
          </h2>
          {isLoading ? (
            <Skeleton className="h-24 w-full" />
          ) : (
            (data?.items ?? []).map((tool) => (
              <Card key={tool.slug}>
                <div className="flex items-center justify-between gap-4 p-4">
                  <div className="min-w-0">
                    <p className="font-medium">
                      {tool.name}{" "}
                      <span className="font-mono text-xs text-[hsl(var(--muted-foreground))]">
                        {tool.slug}
                      </span>
                    </p>
                    <p className="text-xs text-[hsl(var(--muted-foreground))]">
                      {tool.runtime_type} · {tool.install_mode}
                      {tool.version ? ` · ${tool.version}` : ""}
                      {tool.is_active ? "" : " · inactive"}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setEditing(editing === tool.slug ? null : tool.slug)}
                    >
                      Edit
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => toggle.mutate(tool)}>
                      {tool.is_active ? "Deactivate" : "Activate"}
                    </Button>
                  </div>
                </div>
                {editing === tool.slug && (
                  <EditToolLoader slug={tool.slug} onDone={() => setEditing(null)} />
                )}
              </Card>
            ))
          )}
        </section>
      </div>
    </AdminShell>
  );
}
