'use client';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';

export function useJobs(params?: Record<string, string>) {
  return useQuery({ queryKey: ['jobs', params], queryFn: () => api.getJobs(params) });
}
export function useJob(publicId: string) {
  return useQuery({ queryKey: ['job', publicId], queryFn: () => api.getJob(publicId), enabled: !!publicId });
}
export function useJobLogs(publicId: string) {
  return useQuery({ queryKey: ['job-logs', publicId], queryFn: () => api.getJobLogs(publicId), enabled: !!publicId, refetchInterval: 5000 });
}
export function useJobEvents(publicId: string) {
  return useQuery({ queryKey: ['job-events', publicId], queryFn: () => api.getJobEvents(publicId), enabled: !!publicId });
}
export function useJobArtifacts(publicId: string) {
  return useQuery({ queryKey: ['job-artifacts', publicId], queryFn: () => api.getJobArtifacts(publicId), enabled: !!publicId });
}
export function useJobResults(publicId: string) {
  return useQuery({ queryKey: ['job-results', publicId], queryFn: () => api.getJobResults(publicId), enabled: !!publicId });
}
export function useSubmitJob() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.submitJob, onSuccess: () => qc.invalidateQueries({ queryKey: ['jobs'] }) });
}
export function useCancelJob() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.cancelJob, onSuccess: () => { qc.invalidateQueries({ queryKey: ['jobs'] }); qc.invalidateQueries({ queryKey: ['job'] }); } });
}
export function useRetryJob() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.retryJob, onSuccess: () => qc.invalidateQueries({ queryKey: ['jobs'] }) });
}
