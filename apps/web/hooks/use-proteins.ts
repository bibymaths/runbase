import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import type { Page, Protein, ProteinDetail } from "@/types";

export function useProteins(params?: { gene_name?: string; organism?: string; page?: number }) {
  const query = new URLSearchParams();
  if (params?.gene_name) query.set("gene_name", params.gene_name);
  if (params?.organism) query.set("organism", params.organism);
  if (params?.page) query.set("page", String(params.page));

  return useQuery<Page<Protein>>({
    queryKey: ["proteins", params],
    queryFn: () => apiFetch<Page<Protein>>(`/proteins?${query.toString()}`),
  });
}

export function useProtein(id: string) {
  return useQuery<ProteinDetail>({
    queryKey: ["protein", id],
    queryFn: () => apiFetch<ProteinDetail>(`/proteins/${id}`),
    enabled: !!id,
  });
}
