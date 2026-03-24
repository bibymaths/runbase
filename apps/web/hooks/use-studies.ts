import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import type { Page, Study } from "@/types";

export function useStudies(params?: { modality?: string; organism?: string; page?: number }) {
  const query = new URLSearchParams();
  if (params?.modality) query.set("modality", params.modality);
  if (params?.organism) query.set("organism", params.organism);
  if (params?.page) query.set("page", String(params.page));

  return useQuery<Page<Study>>({
    queryKey: ["studies", params],
    queryFn: () => apiFetch<Page<Study>>(`/studies?${query.toString()}`),
  });
}
