"use client";

import { use } from "react";
import { useProtein } from "@/hooks/use-proteins";
import { RecordShell } from "@/components/shells/record-shell";
import { DataTable } from "@/components/ui/data-table";
import type { ColumnDef } from "@tanstack/react-table";
import type { PtmSite } from "@/types";

const ptmColumns: ColumnDef<PtmSite>[] = [
  { accessorKey: "residue", header: "Residue" },
  { accessorKey: "position", header: "Position" },
  { accessorKey: "modification", header: "Modification" },
  { accessorKey: "description", header: "Notes" },
];

export default function ProteinDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: protein, isLoading, error } = useProtein(id);

  if (isLoading) return <p className="text-sm text-gray-400">Loading…</p>;
  if (error || !protein) return <p className="text-sm text-red-500">Protein not found.</p>;

  const facts = [
    { label: "UniProt ID", value: protein.uniprot_id ?? "—" },
    { label: "Gene", value: protein.gene_name ?? "—" },
    { label: "Organism", value: protein.organism ?? "—" },
  ];

  return (
    <RecordShell
      title={protein.gene_name ?? protein.name}
      subtitle={protein.name}
      facts={facts}
      tabs={[
        {
          label: "PTM Sites",
          content: (
            <DataTable columns={ptmColumns} data={protein.ptm_sites ?? []} />
          ),
        },
      ]}
    />
  );
}
