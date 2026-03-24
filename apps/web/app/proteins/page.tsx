"use client";

import Link from "next/link";
import { useProteins } from "@/hooks/use-proteins";
import { DataTable } from "@/components/ui/data-table";
import type { ColumnDef } from "@tanstack/react-table";
import type { Protein } from "@/types";

const columns: ColumnDef<Protein>[] = [
  {
    accessorKey: "gene_name",
    header: "Gene",
    cell: ({ row, getValue }) => (
      <Link
        href={`/proteins/${row.original.id}`}
        className="font-medium text-accent-600 hover:underline"
      >
        {getValue() as string}
      </Link>
    ),
  },
  { accessorKey: "name", header: "Protein Name" },
  { accessorKey: "uniprot_id", header: "UniProt" },
  { accessorKey: "organism", header: "Organism" },
];

export default function ProteinsPage() {
  const { data, isLoading, error } = useProteins();

  if (isLoading) return <p className="text-sm text-gray-400">Loading…</p>;
  if (error) return <p className="text-sm text-red-500">Error loading proteins.</p>;

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Proteins</h1>
      <p className="mt-2 text-sm text-gray-500">
        Protein catalogue with PTM site annotations.
      </p>
      <div className="mt-6">
        <DataTable columns={columns} data={data?.items ?? []} />
      </div>
    </div>
  );
}
