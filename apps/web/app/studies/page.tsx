"use client";

import { useStudies } from "@/hooks/use-studies";
import { DataTable } from "@/components/ui/data-table";
import type { ColumnDef } from "@tanstack/react-table";
import type { Study } from "@/types";

const columns: ColumnDef<Study>[] = [
  { accessorKey: "name", header: "Name" },
  { accessorKey: "modality", header: "Modality" },
  { accessorKey: "organism", header: "Organism" },
  {
    accessorKey: "created_at",
    header: "Created",
    cell: ({ getValue }) => new Date(getValue() as string).toLocaleDateString(),
  },
];

export default function StudiesPage() {
  const { data, isLoading, error } = useStudies();

  if (isLoading) return <p className="text-sm text-gray-400">Loading…</p>;
  if (error) return <p className="text-sm text-red-500">Error loading studies.</p>;

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Studies</h1>
      <p className="mt-2 text-sm text-gray-500">
        Browse all registered studies across modalities.
      </p>
      <div className="mt-6">
        <DataTable columns={columns} data={data?.items ?? []} />
      </div>
    </div>
  );
}
