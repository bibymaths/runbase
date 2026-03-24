"use client";

import { useState } from "react";
import { useStudies } from "@/hooks/use-studies";
import { DataTable } from "@/components/ui/data-table";
import { Pagination } from "@/components/ui/pagination";
import { FilterButton } from "@/components/ui/filter-button";
import { Input } from "@/components/ui/input";
import type { ColumnDef, SortingState } from "@tanstack/react-table";
import type { Study } from "@/types";

const MODALITIES = ["ptm", "rnaseq", "mass_spec"];

const columns: ColumnDef<Study>[] = [
  { accessorKey: "name", header: "Name", enableSorting: true },
  { accessorKey: "modality", header: "Modality", enableSorting: true },
  { accessorKey: "organism", header: "Organism", enableSorting: true },
  {
    accessorKey: "created_at",
    header: "Created",
    enableSorting: true,
    cell: ({ getValue }) => new Date(getValue() as string).toLocaleDateString(),
  },
];

export default function StudiesPage() {
  const [page, setPage] = useState(1);
  const [modality, setModality] = useState<string | undefined>();
  const [organism, setOrganism] = useState("");
  const [sorting, setSorting] = useState<SortingState>([{ id: "created_at", desc: true }]);

  const sort = sorting[0];
  const { data, isLoading, error } = useStudies({
    modality,
    organism: organism || undefined,
    page,
    sort: sort?.id,
    dir: sort ? (sort.desc ? "desc" : "asc") : undefined,
  });

  function handleSortingChange(next: SortingState) {
    setSorting(next);
    setPage(1);
  }

  function handleModality(m: string | undefined) {
    setModality(m);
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
            Modality
          </h3>
          <div className="space-y-0.5">
            <FilterButton active={!modality} onClick={() => handleModality(undefined)}>
              All
            </FilterButton>
            {MODALITIES.map((m) => (
              <FilterButton key={m} active={modality === m} onClick={() => handleModality(m)}>
                {m}
              </FilterButton>
            ))}
          </div>
        </div>
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-gray-400 mb-2">
            Organism
          </h3>
          <Input
            placeholder="Filter…"
            value={organism}
            onChange={(e) => handleOrganism(e.target.value)}
            className="h-8 text-xs"
          />
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Studies</h1>
        <p className="mt-2 text-sm text-gray-500">
          Browse all registered studies across modalities.
        </p>
        <div className="mt-6">
          {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
          {error && <p className="text-sm text-red-500">Error loading studies.</p>}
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
