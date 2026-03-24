"use client";

import { useState } from "react";
import Link from "next/link";
import { useJobs } from "@/hooks/use-jobs";
import { DataTable } from "@/components/ui/data-table";
import { Pagination } from "@/components/ui/pagination";
import type { ColumnDef } from "@tanstack/react-table";
import type { Job } from "@/types";
import { JobSubmitForm } from "@/components/shells/job-shell";
import { FilterButton } from "@/components/ui/filter-button";

const JOB_TYPES = ["global", "local", "lcs"];
const JOB_STATUSES = ["pending", "running", "completed", "failed"];

const STATUS_COLORS: Record<string, string> = {
  completed: "text-emerald-600",
  failed: "text-red-400",
  running: "text-blue-500",
  pending: "text-gray-400",
};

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
      return (
        <span className={`text-xs font-medium ${STATUS_COLORS[status] ?? "text-gray-500"}`}>
          {status}
        </span>
      );
    },
  },
  {
    accessorKey: "created_at",
    header: "Created",
    cell: ({ getValue }) => new Date(getValue() as string).toLocaleString(),
  },
];

export default function JobsPage() {
  const [page, setPage] = useState(1);
  const [jobType, setJobType] = useState<string | undefined>();
  const [status, setStatus] = useState<string | undefined>();

  const { data, isLoading, error } = useJobs({
    job_type: jobType,
    status,
    page,
  });

  function handleJobType(v: string | undefined) {
    setJobType(v);
    setPage(1);
  }

  function handleStatus(v: string | undefined) {
    setStatus(v);
    setPage(1);
  }

  return (
    <div className="flex gap-12">
      {/* Filter sidebar */}
      <aside className="w-40 shrink-0 pt-0.5 space-y-7">
        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-gray-400 mb-3">
            Type
          </p>
          <div className="space-y-0.5">
            <FilterButton active={!jobType} onClick={() => handleJobType(undefined)}>
              All
            </FilterButton>
            {JOB_TYPES.map((t) => (
              <FilterButton key={t} active={jobType === t} onClick={() => handleJobType(t)}>
                {t}
              </FilterButton>
            ))}
          </div>
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-gray-400 mb-3">
            Status
          </p>
          <div className="space-y-0.5">
            <FilterButton active={!status} onClick={() => handleStatus(undefined)}>
              All
            </FilterButton>
            {JOB_STATUSES.map((s) => (
              <FilterButton key={s} active={status === s} onClick={() => handleStatus(s)}>
                {s}
              </FilterButton>
            ))}
          </div>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Alignment Jobs</h1>
        <p className="mt-2 text-sm text-gray-400">
          Submit sequences for global, local, or LCS alignment.
        </p>

        <div className="mt-10">
          <JobSubmitForm />
        </div>

        <div className="mt-12">
          <p className="text-xs font-medium uppercase tracking-widest text-gray-400 mb-5">
            Recent Jobs
          </p>
          {isLoading && <p className="text-sm text-gray-300">Loading…</p>}
          {error && <p className="text-sm text-red-400">Error loading jobs.</p>}
          {data && (
            <>
              <DataTable columns={columns} data={data.items} />
              <Pagination
                page={data.meta.page}
                pageSize={data.meta.page_size}
                total={data.meta.total}
                onPageChange={setPage}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
