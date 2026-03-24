"use client";

import { use } from "react";
import { useJob } from "@/hooks/use-jobs";
import { RecordShell } from "@/components/shells/record-shell";
import { API_BASE } from "@/lib/api";

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: job, isLoading, error } = useJob(id);

  if (isLoading) return <p className="text-sm text-gray-300">Loading…</p>;
  if (error || !job) return <p className="text-sm text-red-400">Job not found.</p>;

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
            <div className="rounded-md bg-gray-950 p-5 font-mono text-xs text-gray-300 overflow-auto max-h-96 scrollbar-thin leading-relaxed">
              {job.logs?.length ? (
                job.logs.map((log, i) => (
                  <div key={i} className="mb-1.5">
                    <span className="text-gray-600 select-none">[{log.level}] </span>
                    {log.message}
                  </div>
                ))
              ) : (
                <span className="text-gray-600">No logs available.</span>
              )}
            </div>
          ),
        },
        {
          label: "Outputs",
          content: (
            <div className="divide-y divide-gray-50 border border-gray-100 rounded-md overflow-hidden">
              {job.outputs?.length ? (
                job.outputs.map((out) => (
                  <div key={out.id} className="flex items-center justify-between px-5 py-3.5 hover:bg-gray-50/60 transition-colors">
                    <span className="text-sm text-gray-700">{out.filename}</span>
                    <a
                      href={`${API_BASE}/files/${out.storage_path}`}
                      download
                      className="text-xs font-medium text-accent-600 hover:underline"
                    >
                      Download
                    </a>
                  </div>
                ))
              ) : (
                <div className="px-5 py-8 text-center text-sm text-gray-300">No outputs.</div>
              )}
            </div>
          ),
        },
        {
          label: "Parameters",
          content: (
            <dl className="divide-y divide-gray-50 border border-gray-100 rounded-md overflow-hidden">
              {job.params?.length ? (
                job.params.map((p) => (
                  <div key={p.key} className="flex items-baseline justify-between px-5 py-3">
                    <dt className="text-xs font-medium text-gray-400 uppercase tracking-wide w-40 shrink-0">{p.key}</dt>
                    <dd className="text-sm text-gray-900 text-right">{p.value}</dd>
                  </div>
                ))
              ) : (
                <div className="px-5 py-8 text-center text-sm text-gray-300">No parameters.</div>
              )}
            </dl>
          ),
        },
      ]}
    />
  );
}
