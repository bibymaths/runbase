import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import type { Page, Job, JobDetail } from "@/types";

export function useJobs(params?: { job_type?: string; status?: string; page?: number }) {
  const query = new URLSearchParams();
  if (params?.job_type) query.set("job_type", params.job_type);
  if (params?.status) query.set("status", params.status);
  if (params?.page) query.set("page", String(params.page));

  return useQuery<Page<Job>>({
    queryKey: ["jobs", params],
    queryFn: () => apiFetch<Page<Job>>(`/jobs?${query.toString()}`),
  });
}

export function useJob(id: string) {
  return useQuery<JobDetail>({
    queryKey: ["job", id],
    queryFn: () => apiFetch<JobDetail>(`/jobs/${id}`),
    enabled: !!id,
  });
}

export function useCreateJob() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: { job_type: string; sequence_a: string; sequence_b: string; params?: Record<string, string> }) =>
      apiFetch<Job>("/jobs", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}
