"use client";

import { use } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { RecordShell } from "@/components/shells/record-shell";
import type { Study } from "@/types";

export default function StudyDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: study, isLoading, error } = useQuery<Study>({
    queryKey: ["study", id],
    queryFn: () => apiFetch<Study>(`/studies/${id}`),
    enabled: !!id,
  });

  if (isLoading) return <p className="text-sm text-gray-400">Loading…</p>;
  if (error || !study) return <p className="text-sm text-red-500">Study not found.</p>;

  const facts = [
    { label: "Modality", value: study.modality ?? "—" },
    { label: "Organism", value: study.organism ?? "—" },
    { label: "Created", value: new Date(study.created_at).toLocaleDateString() },
  ];

  return (
    <RecordShell
      title={study.name}
      subtitle={study.description ?? undefined}
      facts={facts}
      tabs={[]}
    />
  );
}
