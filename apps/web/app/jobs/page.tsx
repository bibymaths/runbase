"use client";

import Link from "next/link";
import { useJobs } from "@/hooks/use-jobs";
import { DataTable } from "@/components/ui/data-table";
import type { ColumnDef } from "@tanstack/react-table";
import type { Job } from "@/types";
import { JobSubmitForm } from "@/components/shells/job-shell";

const columns: ColumnDef<Job>[] = [
  {
    accessorKey: "id",
    header: "Job ID",
    cell: ({ row, getValue }) => (
      <Link
        href={`/jobs/${row.original.id}`}
        className="font-mono text-xs text-accent-600 hover:underline"
      >
        {(getValue() as string).slice(0, 8)}…
      </Link>
    ),
  },
  { accessorKey: "job_type", header: "Type" },
  {
    accessorKey: "status",
    header: "Status",
    cell: ({ getValue }) => {
      const status = getValue() as string;
      const color = status === "completed" ? "text-green-600" : status === "failed" ? "text-red-500" : "text-yellow-600";
      return <span className={`text-xs font-medium ${color}`}>{status}</span>;
    },
  },
  {
    accessorKey: "created_at",
    header: "Created",
    cell: ({ getValue }) => new Date(getValue() as string).toLocaleString(),
  },
];

export default function JobsPage() {
  const { data, isLoading, error } = useJobs();

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Alignment Jobs</h1>
      <p className="mt-2 text-sm text-gray-500">
        Submit sequences for global, local, or LCS alignment.
      </p>

      <div className="mt-8">
        <JobSubmitForm />
      </div>

      <div className="mt-10">
        <h2 className="text-base font-medium text-gray-700 mb-4">Recent Jobs</h2>
        {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
        {error && <p className="text-sm text-red-500">Error loading jobs.</p>}
        {data && <DataTable columns={columns} data={data.items} />}
      </div>
    </div>
  );
}
