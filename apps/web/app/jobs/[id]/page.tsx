"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import {
  useJob,
  useIncrementalLogs,
  useJobArtifacts,
  useJobEvents,
  useCancelJob,
  useRetryJob,
} from "@/hooks/use-jobs";
import { StatusBadge } from "@/components/ui/status-badge";
import { Skeleton } from "@/components/ui/skeleton";
import type { Job, JobLog, Artifact, JobEvent, JobStatus } from "@/types";
import { api } from "@/lib/api";
import { JobDependencies } from "@/components/jobs/dependencies";

const TERMINAL = new Set(["succeeded", "failed", "cancelled", "timed_out"]);
import { toast } from "sonner";
import {
  Download,
  RefreshCw,
  XCircle,
  Terminal,
  Package,
  Activity,
  AlertTriangle,
} from "lucide-react";

const TABS = ["Logs", "Artifacts", "Timeline"] as const;
type Tab = (typeof TABS)[number];

function MetaCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
      <p className="text-xs text-[hsl(var(--muted-foreground))] uppercase tracking-wider">
        {label}
      </p>
      <p className="mt-1.5 text-sm font-medium truncate">{value}</p>
    </div>
  );
}

const STREAM_COLORS: Record<string, string> = {
  stderr: "text-red-400",
  system: "text-yellow-400/70",
  stdout: "",
};

function LogViewer({
  job,
  logs,
  isLoading,
}: {
  job: Job;
  logs: JobLog[];
  isLoading: boolean;
}) {
  const [filter, setFilter] = useState<"all" | "stdout" | "stderr" | "system">(
    "all"
  );

  // If seashells session is active and job is running, embed iframe
  if (job.seashells_session_url && job.status === "running") {
    return (
      <div>
        <div className="mb-3 flex items-center gap-2 text-xs text-accent-500">
          <span className="h-1.5 w-1.5 rounded-full bg-accent-500 animate-pulse" />
          Live console via seashells.io
        </div>
        <iframe
          src={job.seashells_session_url}
          className="w-full h-96 rounded-lg border border-[hsl(var(--border))] bg-gray-950"
          title="Live console"
        />
      </div>
    );
  }

  const filtered = filter === "all" ? logs : logs.filter((l) => l.stream_type === filter);

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        {(["all", "stdout", "stderr", "system"] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
              filter === f
                ? "bg-accent-500 text-white"
                : "bg-[hsl(var(--muted))] text-[hsl(var(--muted-foreground))] hover:text-accent-500"
            }`}
          >
            {f}
          </button>
        ))}
        <span className="ml-auto text-xs text-[hsl(var(--muted-foreground))]">
          {filtered.length} line{filtered.length !== 1 ? "s" : ""}
        </span>
      </div>

      {isLoading && (
        <div className="space-y-1.5">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-4 w-full" />
          ))}
        </div>
      )}

      {!isLoading && filtered.length === 0 && (
        <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-8 text-center">
          <Terminal className="mx-auto mb-2 h-6 w-6 text-[hsl(var(--muted-foreground))]" />
          <p className="text-sm text-[hsl(var(--muted-foreground))]">
            No logs available.
          </p>
        </div>
      )}

      {!isLoading && filtered.length > 0 && (
        <div className="rounded-lg border border-[hsl(var(--border))] bg-gray-950 p-4 font-mono text-xs text-green-300 max-h-[500px] overflow-y-auto space-y-0.5 scroll-smooth">
          {filtered.map((l: JobLog) => (
            <div
              key={l.id}
              className={STREAM_COLORS[l.stream_type] ?? ""}
            >
              <span className="text-gray-600 mr-2 select-none">
                [{l.stream_type}]
              </span>
              <span className="whitespace-pre-wrap break-all">{l.content}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ArtifactPanel({ artifacts }: { artifacts: Artifact[] }) {
  if (artifacts.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-10 text-center">
        <Package className="mx-auto mb-2 h-7 w-7 text-[hsl(var(--muted-foreground))]" />
        <p className="text-sm text-[hsl(var(--muted-foreground))]">
          No artifacts produced.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {artifacts.map((a: Artifact) => (
        <div
          key={a.id}
          className="flex items-center justify-between rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4"
        >
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="text-sm font-medium truncate">{a.file_name}</p>
              {a.is_primary && (
                <span className="shrink-0 rounded-full bg-accent-100 dark:bg-accent-900/40 px-2 py-0.5 text-xs font-medium text-accent-700 dark:text-accent-300">
                  primary
                </span>
              )}
            </div>
            <p className="text-xs text-[hsl(var(--muted-foreground))] mt-0.5">
              {a.mime_type ?? "unknown"} ·{" "}
              {a.size_bytes < 1024
                ? `${a.size_bytes} B`
                : `${(a.size_bytes / 1024).toFixed(1)} KB`}
              {a.category ? ` · ${a.category}` : ""}
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              api
                .downloadArtifact(a.id, a.file_name ?? a.logical_name ?? "download")
                .catch((err: Error) => toast.error(err.message))
            }
            className="ml-4 shrink-0 inline-flex items-center gap-1.5 rounded-md bg-accent-500 px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-600 transition-colors"
          >
            <Download className="h-3 w-3" />
            Download
          </button>
        </div>
      ))}
    </div>
  );
}

const EVENT_LEVEL_COLORS: Record<string, string> = {
  info: "text-[hsl(var(--muted-foreground))]",
  warning: "text-yellow-600 dark:text-yellow-400",
  error: "text-red-600 dark:text-red-400",
  debug: "text-[hsl(var(--muted-foreground))]/60",
};

function TimelinePanel({ events }: { events: JobEvent[] }) {
  if (events.length === 0) {
    return (
      <div className="rounded-lg border border-dashed border-[hsl(var(--border))] p-10 text-center">
        <Activity className="mx-auto mb-2 h-7 w-7 text-[hsl(var(--muted-foreground))]" />
        <p className="text-sm text-[hsl(var(--muted-foreground))]">
          No events recorded.
        </p>
      </div>
    );
  }

  return (
    <div className="relative space-y-0">
      {events.map((e: JobEvent, idx) => (
        <div key={e.id} className="flex gap-4 group">
          <div className="flex flex-col items-center">
            <div className="h-2 w-2 rounded-full bg-accent-500 mt-1.5 shrink-0" />
            {idx < events.length - 1 && (
              <div className="w-px flex-1 bg-[hsl(var(--border))] mt-1" />
            )}
          </div>
          <div className="pb-5 min-w-0">
            <div className="flex flex-wrap items-baseline gap-2">
              <span className="text-xs text-[hsl(var(--muted-foreground))] tabular-nums">
                {new Date(e.created_at).toLocaleTimeString()}
              </span>
              <span className="text-xs font-semibold text-accent-500">
                {e.event_type}
              </span>
              {e.level && (
                <span
                  className={`text-xs ${EVENT_LEVEL_COLORS[e.level] ?? ""}`}
                >
                  [{e.level}]
                </span>
              )}
            </div>
            {e.message && (
              <p className="mt-0.5 text-sm text-[hsl(var(--foreground))]">
                {e.message}
              </p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function JobDetailPage() {
  const params = useParams();
  const publicId = params.id as string;
  const [activeTab, setActiveTab] = useState<Tab>("Logs");

  const { data: job, isLoading } = useJob(publicId);
  const j = job as Job | undefined;
  const { logs, isLoading: logsLoading, isLive } = useIncrementalLogs(publicId, j?.status);
  const { data: artifactsData } = useJobArtifacts(publicId);
  const { data: eventsData } = useJobEvents(publicId);
  const cancelMut = useCancelJob();
  const retryMut = useRetryJob();

  const artifacts = (artifactsData as Artifact[]) || [];
  const events = (eventsData as JobEvent[]) || [];

  if (isLoading) {
    return (
      <div className="space-y-6">
        <div className="flex items-center gap-4">
          <Skeleton className="h-5 w-16" />
          <Skeleton className="h-7 w-56" />
          <Skeleton className="h-6 w-20 rounded-full" />
        </div>
        <div className="grid gap-4 sm:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div
              key={i}
              className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4 space-y-2"
            >
              <Skeleton className="h-3 w-16" />
              <Skeleton className="h-4 w-28" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (!j) {
    return (
      <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-800 p-6 text-center">
        <AlertTriangle className="mx-auto mb-2 h-6 w-6 text-red-500" />
        <p className="text-sm text-red-700 dark:text-red-300">
          Job not found.
        </p>
        <Link
          href="/jobs"
          className="mt-2 inline-block text-sm text-accent-500 hover:underline"
        >
          ← Back to Jobs
        </Link>
      </div>
    );
  }

  const canCancel = ["pending", "queued", "running"].includes(j.status);
  const canRetry = ["failed", "cancelled", "timed_out"].includes(j.status);

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-center gap-3">
        <Link
          href="/jobs"
          className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500 transition-colors"
        >
          ← Jobs
        </Link>
        <h1 className="text-xl font-bold font-mono text-[hsl(var(--foreground))]">
          {j.public_id}
        </h1>
        <StatusBadge status={j.status as JobStatus} />
        <div className="ml-auto flex gap-2">
          {canCancel && (
            <button
              type="button"
              disabled={cancelMut.isPending}
              onClick={() =>
                cancelMut.mutate(publicId, {
                  onSuccess: () => toast.success("Job cancelled"),
                  onError: (e) => toast.error(e.message),
                })
              }
              className="inline-flex items-center gap-1.5 rounded-md border border-red-300 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50 dark:hover:bg-red-950 transition-colors disabled:opacity-50"
            >
              <XCircle className="h-3 w-3" />
              Cancel
            </button>
          )}
          {canRetry && (
            <button
              type="button"
              disabled={retryMut.isPending}
              onClick={() =>
                retryMut.mutate(publicId, {
                  onSuccess: () => toast.success("Job queued for retry"),
                  onError: (e) => toast.error(e.message),
                })
              }
              className="inline-flex items-center gap-1.5 rounded-md bg-accent-500 px-3 py-1.5 text-xs font-medium text-white hover:bg-accent-600 transition-colors disabled:opacity-50"
            >
              <RefreshCw className="h-3 w-3" />
              Retry
            </button>
          )}
        </div>
      </div>

      {/* Meta grid */}
      <div className="grid gap-3 grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
        <MetaCard
          label="Created"
          value={j.created_at ? new Date(j.created_at).toLocaleString() : "—"}
        />
        <MetaCard
          label="Started"
          value={j.started_at ? new Date(j.started_at).toLocaleString() : "—"}
        />
        <MetaCard
          label="Finished"
          value={
            j.finished_at ? new Date(j.finished_at).toLocaleString() : "—"
          }
        />
        <MetaCard label="Exit Code" value={String(j.exit_code ?? "—")} />
        <MetaCard label="Retries" value={String(j.retry_count)} />
        <MetaCard label="Runner" value={j.runner_host ?? "—"} />
      </div>

      {TERMINAL.has(j.status) && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <button
            type="button"
            onClick={() =>
              api.downloadRoCrate(publicId).catch((err: Error) => toast.error(err.message))
            }
            className="inline-flex items-center gap-1.5 rounded-md border border-[hsl(var(--border))] px-3 py-1.5 hover:border-accent-400"
          >
            <Download className="h-3.5 w-3.5" />
            Download provenance (RO-Crate)
          </button>
          <span className="text-xs text-[hsl(var(--muted-foreground))]">
            Inputs, tool and environment, outputs with checksums, logs and times, in one zip.
          </span>
        </div>
      )}

      <JobDependencies publicId={publicId} />

      {/* Failure reason */}
      {j.failure_reason && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-800 p-4 flex gap-3">
          <AlertTriangle className="h-4 w-4 text-red-500 shrink-0 mt-0.5" />
          <p className="text-sm text-red-700 dark:text-red-300">
            {j.failure_reason}
          </p>
        </div>
      )}

      {/* Tabs */}
      <div>
        <div className="flex gap-1 border-b border-[hsl(var(--border))] mb-6">
          {TABS.map((tab) => {
            const count =
              tab === "Logs"
                ? logs.length
                : tab === "Artifacts"
                  ? artifacts.length
                  : events.length;
            return (
              <button
                key={tab}
                type="button"
                onClick={() => setActiveTab(tab)}
                className={`px-4 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px ${
                  activeTab === tab
                    ? "border-accent-500 text-accent-500"
                    : "border-transparent text-[hsl(var(--muted-foreground))] hover:text-[hsl(var(--foreground))]"
                }`}
              >
                {tab}
                {count > 0 && (
                  <span className="ml-1.5 rounded-full bg-[hsl(var(--muted))] px-1.5 py-0.5 text-xs tabular-nums">
                    {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {activeTab === "Logs" && isLive && (
          <p className="mb-2 inline-flex items-center gap-1.5 text-xs text-accent-500" role="status">
            <span className="h-2 w-2 animate-pulse rounded-full bg-accent-500" />
            Live: new output appears as it arrives
          </p>
        )}
        {activeTab === "Logs" && (
          <LogViewer job={j} logs={logs} isLoading={logsLoading} />
        )}
        {activeTab === "Artifacts" && (
          <ArtifactPanel artifacts={artifacts} />
        )}
        {activeTab === "Timeline" && <TimelinePanel events={events} />}
      </div>
    </div>
  );
}
