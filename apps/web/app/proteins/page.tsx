"use client";

import { useState } from "react";
import Link from "next/link";
import { useProteins } from "@/hooks/use-proteins";
import { DataTable } from "@/components/ui/data-table";
import { Pagination } from "@/components/ui/pagination";
import { Input } from "@/components/ui/input";
import type { ColumnDef, SortingState } from "@tanstack/react-table";
import type { Protein } from "@/types";

const columns: ColumnDef<Protein>[] = [
  {
    accessorKey: "gene_name",
    header: "Gene",
    enableSorting: true,
    cell: ({ row, getValue }) => (
      <Link
        href={`/proteins/${row.original.id}`}
        className="font-medium text-accent-600 hover:underline"
      >
        {getValue() as string}
      </Link>
    ),
  },
  { accessorKey: "name", header: "Protein Name", enableSorting: true },
  { accessorKey: "uniprot_id", header: "UniProt", enableSorting: true },
  { accessorKey: "organism", header: "Organism", enableSorting: true },
];

export default function ProteinsPage() {
  const [page, setPage] = useState(1);
  const [geneName, setGeneName] = useState("");
  const [organism, setOrganism] = useState("");
  const [sorting, setSorting] = useState<SortingState>([{ id: "gene_name", desc: false }]);

  const sort = sorting[0];
  const { data, isLoading, error } = useProteins({
    gene_name: geneName || undefined,
    organism: organism || undefined,
    page,
    sort: sort?.id,
    dir: sort ? (sort.desc ? "desc" : "asc") : undefined,
  });

  function handleSortingChange(next: SortingState) {
    setSorting(next);
    setPage(1);
  }

  function handleGene(v: string) {
    setGeneName(v);
    setPage(1);
  }

  function handleOrganism(v: string) {
    setOrganism(v);
    setPage(1);
  }

  return (
    <div className="flex gap-10">
      {/* Filter sidebar */}
      <aside className="w-44 shrink-0 space-y-6 pt-1">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">
            Gene
          </h3>
          <Input
            placeholder="e.g. EGFR"
            value={geneName}
            onChange={(e) => handleGene(e.target.value)}
            className="h-8 text-xs"
          />
        </div>
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">
            Organism
          </h3>
          <Input
            placeholder="e.g. Homo sapiens"
            value={organism}
            onChange={(e) => handleOrganism(e.target.value)}
            className="h-8 text-xs"
          />
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Proteins</h1>
        <p className="mt-2 text-sm text-gray-500">
          Protein catalogue with PTM site annotations.
        </p>
        <div className="mt-6">
          {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
          {error && <p className="text-sm text-red-500">Error loading proteins.</p>}
          {data && (
            <>
              <DataTable
                columns={columns}
                data={data.items}
                sorting={sorting}
                onSortingChange={handleSortingChange}
              />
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
