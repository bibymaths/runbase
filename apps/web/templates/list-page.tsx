/**
 * Template — copy this file to scaffold a new list/browse page.
 *
 * This file lives outside ``app/`` intentionally: it is NOT a Next.js route.
 * Copy it to ``app/<your-entity>/page.tsx`` when adding a new entity page.
 *
 * Replace every occurrence of "Widget" / "widget" / "widgets" with your
 * entity name.  Steps:
 *   1. Copy to ``app/<your-entity>/page.tsx``.
 *   2. Add the entity type to ``types/index.ts``.
 *   3. Add a ``hooks/use-<entity>.ts`` hook mirroring ``hooks/use-studies.ts``.
 *   4. Define column definitions below and update the filter set.
 *   5. Remove this comment block.
 */
"use client";

import { useState } from "react";
import type { ColumnDef, SortingState } from "@tanstack/react-table";
import { DataTable } from "@/components/ui/data-table";
import { FilterButton } from "@/components/ui/filter-button";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
// import { useWidgets } from "@/hooks/use-widgets";
// import type { Widget } from "@/types";

// ---------------------------------------------------------------------------
// Replace with your entity type (add to types/index.ts first).
// ---------------------------------------------------------------------------
interface Widget {
  id: string;
  name: string;
  category: string | null;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Extend or replace these filter values.
// ---------------------------------------------------------------------------
const CATEGORIES = ["type-a", "type-b"];

// ---------------------------------------------------------------------------
// Define TanStack Table column definitions for your entity.
// ---------------------------------------------------------------------------
const columns: ColumnDef<Widget>[] = [
  { accessorKey: "name", header: "Name", enableSorting: true },
  { accessorKey: "category", header: "Category", enableSorting: true },
  {
    accessorKey: "created_at",
    header: "Created",
    enableSorting: true,
    cell: ({ getValue }) => new Date(getValue() as string).toLocaleDateString(),
  },
];

export default function WidgetsPage() {
  const [page, setPage] = useState(1);
  const [category, setCategory] = useState<string | undefined>();
  const [search, setSearch] = useState("");
  const [sorting, setSorting] = useState<SortingState>([{ id: "created_at", desc: true }]);

  const sort = sorting[0];

  // Replace the stub below with the real hook once wired:
  // const { data, isLoading, error } = useWidgets({
  //   category,
  //   search: search || undefined,
  //   page,
  //   sort: sort?.id,
  //   dir: sort ? (sort.desc ? "desc" : "asc") : undefined,
  // });
  //
  // Replace this inline stub type with the imported Page<Widget> type once the
  // hook is wired: `import type { Page } from "@/types"`.
  const data = null as { items: Widget[]; meta: { total: number; page: number; page_size: number } } | null;
  const isLoading = false;
  const error = null;
  void sort;
  void page;

  function handleSortingChange(next: SortingState) {
    setSorting(next);
    setPage(1);
  }

  function handleCategory(c: string | undefined) {
    setCategory(c);
    setPage(1);
  }

  function handleSearch(v: string) {
    setSearch(v);
    setPage(1);
  }

  return (
    <div className="flex gap-12">
      {/* Filter sidebar */}
      <aside className="w-40 shrink-0 pt-0.5 space-y-7">
        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-gray-400 mb-3">
            Category
          </p>
          <div className="space-y-0.5">
            <FilterButton active={!category} onClick={() => handleCategory(undefined)}>
              All
            </FilterButton>
            {CATEGORIES.map((c) => (
              <FilterButton key={c} active={category === c} onClick={() => handleCategory(c)}>
                {c}
              </FilterButton>
            ))}
          </div>
        </div>

        <div>
          <p className="text-xs font-medium uppercase tracking-widest text-gray-400 mb-3">
            Search
          </p>
          <Input
            placeholder="Filter…"
            value={search}
            onChange={(e) => handleSearch(e.target.value)}
            className="h-8 text-xs"
          />
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-gray-900">Widgets</h1>
        <p className="mt-2 text-sm text-gray-400">Browse all widgets.</p>

        <div className="mt-8">
          {isLoading && <p className="text-sm text-gray-300">Loading…</p>}
          {error && <p className="text-sm text-red-400">Error loading widgets.</p>}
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
