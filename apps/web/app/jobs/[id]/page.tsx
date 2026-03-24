"use client";

import { use } from "react";
import { useJob } from "@/hooks/use-jobs";
import { RecordShell } from "@/components/shells/record-shell";
import { API_BASE } from "@/lib/api";

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: job, isLoading, error } = useJob(id);

  if (isLoading) return <p className="text-sm text-gray-400">Loading…</p>;
  if (error || !job) return <p className="text-sm text-red-500">Job not found.</p>;

  const facts = [
    { label: "Type", value: job.job_type },
    { label: "Status", value: job.status },
    { label: "Created", value: new Date(job.created_at).toLocaleString() },
  ];

  return (
    <RecordShell
      title={`Job ${job.id.slice(0, 8)}…`}
      subtitle={`${job.job_type} alignment`}
      facts={facts}
      tabs={[
        {
          label: "Logs",
          content: (
            <div className="rounded-md bg-gray-950 p-4 font-mono text-xs text-gray-200 overflow-auto max-h-96">
              {job.logs?.map((log, i) => (
                <div key={i} className="mb-1">
                  <span className="text-gray-400">[{log.level}]</span> {log.message}
                </div>
              ))}
            </div>
          ),
        },
        {
          label: "Outputs",
          content: (
            <div className="space-y-2">
              {job.outputs?.map((out) => (
                <div key={out.id} className="flex items-center justify-between rounded-md border border-gray-200 px-4 py-3">
                  <span className="text-sm font-medium text-gray-700">{out.filename}</span>
                  <a
                    href={`${API_BASE}/files/${out.storage_path}`}
                    download
                    className="text-xs text-accent-600 hover:underline"
                  >
                    Download
                  </a>
                </div>
              ))}
            </div>
          ),
        },
        {
          label: "Parameters",
          content: (
            <dl className="grid grid-cols-2 gap-3 text-sm">
              {job.params?.map((p) => (
                <div key={p.key}>
                  <dt className="font-medium text-gray-500">{p.key}</dt>
                  <dd className="mt-0.5 text-gray-900">{p.value}</dd>
                </div>
              ))}
            </dl>
          ),
        },
      ]}
    />
  );
}
