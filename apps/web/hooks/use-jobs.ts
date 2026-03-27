'use client';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, useEffect, useRef } from 'react';
import { api } from '@/lib/api';
import type { JobLog } from '@/types';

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

const TERMINAL_STATUSES = new Set(['succeeded', 'failed', 'cancelled', 'timed_out']);

/**
 * Incrementally polls job logs per stream type so each request only fetches
 * chunks newer than those already received. This avoids re-downloading the
 * full log history on every 5-second tick for long-running jobs.
 *
 * Polling stops automatically once the job reaches a terminal status.
 * Log state is only reset when `publicId` changes — status transitions do not
 * clear accumulated logs.
 */
export function useIncrementalLogs(publicId: string, jobStatus: string | undefined) {
  const [logs, setLogs] = useState<JobLog[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  // Track the last seen chunk_index per stream independently to avoid
  // cross-stream cursor confusion (chunk_index is per job+stream_type).
  const afterChunkRef = useRef<Record<string, number>>({});
  // Keep a ref for jobStatus so the polling interval can check it without
  // being listed as a dependency (which would cause log state to reset on
  // every status transition, e.g. undefined → running → succeeded).
  const jobStatusRef = useRef(jobStatus);
  useEffect(() => {
    jobStatusRef.current = jobStatus;
  });

  useEffect(() => {
    if (!publicId) return;
    // Reset accumulated state only when the job ID changes.
    setLogs([]);
    afterChunkRef.current = {};
    setIsLoading(true);

    let cancelled = false;

    const fetchIncremental = async () => {
      try {
        const streams = ['stdout', 'stderr', 'system'] as const;
        const results = await Promise.all(
          streams.map((s) => {
            const params: Record<string, string> = { stream: s };
            const after = afterChunkRef.current[s];
            if (after !== undefined) params.after_chunk = String(after);
            // api.getJobLogs returns unknown; cast to array with empty fallback
            return api.getJobLogs(publicId, params).then(
              (r) => (Array.isArray(r) ? (r as JobLog[]) : []),
            );
          }),
        );
        if (cancelled) return;
        const newChunks = results.flat();
        if (newChunks.length > 0) {
          for (const chunk of newChunks) {
            const cur = afterChunkRef.current[chunk.stream_type] ?? -1;
            if (chunk.chunk_index > cur) {
              afterChunkRef.current[chunk.stream_type] = chunk.chunk_index;
            }
          }
          setLogs((prev) => {
            const combined = [...prev, ...newChunks];
            combined.sort(
              (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
            );
            return combined;
          });
        }
        if (!cancelled) setIsLoading(false);
      } catch {
        if (!cancelled) setIsLoading(false);
      }
    };

    // Always do an initial fetch regardless of terminal status.
    fetchIncremental();

    // The interval self-terminates via the jobStatusRef so we don't add
    // jobStatus to the dependency array (which would reset log state).
    const interval = setInterval(() => {
      if (TERMINAL_STATUSES.has(jobStatusRef.current ?? '')) {
        clearInterval(interval);
        return;
      }
      fetchIncremental();
    }, 5000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [publicId]); // eslint-disable-line react-hooks/exhaustive-deps -- jobStatus tracked via ref

  return { logs, isLoading };
}
