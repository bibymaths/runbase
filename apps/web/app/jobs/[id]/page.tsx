"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useJob, useJobLogs, useJobArtifacts, useJobEvents, useCancelJob, useRetryJob } from "@/hooks/use-jobs";
import type { Job, JobLog, Artifact, JobEvent } from "@/types";
import { api } from "@/lib/api";

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  queued: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-200",
  running: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-200",
  succeeded: "bg-accent-100 text-accent-800 dark:bg-accent-900 dark:text-accent-200",
  failed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-200",
  cancelled: "bg-gray-100 text-gray-600 dark:bg-gray-800 dark:text-gray-400",
  timed_out: "bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200",
};

export default function JobDetailPage() {
  const params = useParams();
  const publicId = params.id as string;
  const { data: job, isLoading } = useJob(publicId);
  const { data: logsData } = useJobLogs(publicId);
  const { data: artifactsData } = useJobArtifacts(publicId);
  const { data: eventsData } = useJobEvents(publicId);
  const cancelMut = useCancelJob();
  const retryMut = useRetryJob();

  const j = job as Job | undefined;
  const logs = (logsData as JobLog[]) || [];
  const artifacts = (artifactsData as Artifact[]) || [];
  const events = (eventsData as JobEvent[]) || [];

  if (isLoading) return <p className="text-sm text-[hsl(var(--muted-foreground))]">Loading…</p>;
  if (!j) return <p className="text-sm text-red-500">Job not found.</p>;

  const canCancel = ["pending", "queued", "running"].includes(j.status);
  const canRetry = ["failed", "cancelled", "timed_out"].includes(j.status);

  return (
    <div className="space-y-8">
      <div className="flex items-center gap-4">
        <Link href="/jobs" className="text-sm text-[hsl(var(--muted-foreground))] hover:text-accent-500">← Jobs</Link>
        <h1 className="text-2xl font-bold font-mono">{j.public_id}</h1>
        <span className={`rounded-full px-3 py-1 text-xs font-medium ${STATUS_COLORS[j.status] || ""}`}>{j.status}</span>
        {canCancel && (
          <button onClick={() => cancelMut.mutate(publicId)} className="ml-auto rounded-md border border-red-300 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50 dark:hover:bg-red-950">
            Cancel
          </button>
        )}
        {canRetry && (
          <button onClick={() => retryMut.mutate(publicId)} className="ml-auto rounded-md bg-accent-500 px-3 py-1.5 text-xs text-white hover:bg-accent-600">
            Retry
          </button>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        {[
          ["Created", j.created_at ? new Date(j.created_at).toLocaleString() : "—"],
          ["Started", j.started_at ? new Date(j.started_at).toLocaleString() : "—"],
          ["Finished", j.finished_at ? new Date(j.finished_at).toLocaleString() : "—"],
          ["Exit Code", j.exit_code ?? "—"],
          ["Retry Count", j.retry_count],
          ["Runner", j.runner_host || "—"],
        ].map(([label, val]) => (
          <div key={String(label)} className="rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-4">
            <p className="text-xs text-[hsl(var(--muted-foreground))]">{String(label)}</p>
            <p className="mt-1 text-sm font-medium">{String(val)}</p>
          </div>
        ))}
      </div>

      {j.failure_reason && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950 dark:border-red-800 p-4">
          <p className="text-sm text-red-700 dark:text-red-300">{j.failure_reason}</p>
        </div>
      )}

      {j.seashells_session_url && (
        <section>
          <h2 className="text-lg font-semibold mb-2">Live Console</h2>
          <iframe src={j.seashells_session_url} className="w-full h-80 rounded-lg border border-[hsl(var(--border))] bg-gray-900" title="Live console" />
        </section>
      )}

      <section>
        <h2 className="text-lg font-semibold mb-2">Logs</h2>
        {logs.length === 0 ? (
          <p className="text-sm text-[hsl(var(--muted-foreground))]">No logs available.</p>
        ) : (
          <div className="rounded-lg border border-[hsl(var(--border))] bg-gray-950 p-4 font-mono text-xs text-green-400 max-h-96 overflow-y-auto space-y-0.5">
            {logs.map((l: JobLog) => (
              <div key={l.id} className={l.stream_type === "stderr" ? "text-red-400" : ""}>
                <span className="text-gray-600 mr-2">[{l.stream_type}:{l.chunk_index}]</span>
                {l.content}
              </div>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-2">Artifacts</h2>
        {artifacts.length === 0 ? (
          <p className="text-sm text-[hsl(var(--muted-foreground))]">No artifacts.</p>
        ) : (
          <div className="space-y-2">
            {artifacts.map((a: Artifact) => (
              <div key={a.id} className="flex items-center justify-between rounded-lg border border-[hsl(var(--border))] bg-[hsl(var(--card))] p-3">
                <div>
                  <p className="text-sm font-medium">{a.file_name}</p>
                  <p className="text-xs text-[hsl(var(--muted-foreground))]">{a.mime_type} · {(a.size_bytes / 1024).toFixed(1)} KB</p>
                </div>
                <a href={api.artifactDownloadUrl(a.id)} className="rounded-md bg-accent-500 px-3 py-1.5 text-xs text-white hover:bg-accent-600">
                  Download
                </a>
              </div>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="text-lg font-semibold mb-2">Events</h2>
        {events.length === 0 ? (
          <p className="text-sm text-[hsl(var(--muted-foreground))]">No events.</p>
        ) : (
          <div className="space-y-2">
            {events.map((e: JobEvent) => (
              <div key={e.id} className="flex gap-3 text-sm">
                <span className="text-xs text-[hsl(var(--muted-foreground))] whitespace-nowrap">{new Date(e.created_at).toLocaleTimeString()}</span>
                <span className="font-medium text-accent-500">{e.event_type}</span>
                <span className="text-[hsl(var(--muted-foreground))]">{e.message}</span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
