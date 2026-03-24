import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import type { Page, Study } from "@/types";

interface StudiesParams {
  modality?: string;
  organism?: string;
  page?: number;
  page_size?: number;
  sort?: string;
  dir?: "asc" | "desc";
}

export function useStudies(params?: StudiesParams) {
  const query = new URLSearchParams();
  if (params?.modality) query.set("modality", params.modality);
  if (params?.organism) query.set("organism", params.organism);
  if (params?.page) query.set("page", String(params.page));
  if (params?.page_size) query.set("page_size", String(params.page_size));
  if (params?.sort) query.set("sort", params.sort);
  if (params?.dir) query.set("dir", params.dir);

  return useQuery<Page<Study>>({
    queryKey: ["studies", params],
    queryFn: () => apiFetch<Page<Study>>(`/studies?${query.toString()}`),
  });
}
