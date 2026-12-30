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
 * A job's logs, live. Streams the output as it arrives (api.streamJobLogs);
 * if the stream fails, falls back to polling only the chunks newer than those
 * already received, every 5 seconds, until the job reaches a terminal status.
 * Log state is only reset when `publicId` changes.
 */
export function useIncrementalLogs(publicId: string, jobStatus: string | undefined) {
  const [logs, setLogs] = useState<JobLog[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isLive, setIsLive] = useState(false);
  // The last chunk_index seen per stream (chunk_index counts per job and stream).
  const afterChunkRef = useRef<Record<string, number>>({});
  // jobStatus through a ref, so a status change does not reset the logs.
  const jobStatusRef = useRef(jobStatus);
  useEffect(() => {
    jobStatusRef.current = jobStatus;
  });

  useEffect(() => {
    if (!publicId) return;
    setLogs([]);
    afterChunkRef.current = {};
    setIsLoading(true);

    let cancelled = false;
    let interval: ReturnType<typeof setInterval> | undefined;
    const controller = new AbortController();

    const add = (chunks: JobLog[]) => {
      const fresh = chunks.filter(
        (c) => c.chunk_index > (afterChunkRef.current[c.stream_type] ?? -1),
      );
      if (fresh.length === 0) return;
      for (const c of fresh) afterChunkRef.current[c.stream_type] = c.chunk_index;
      setLogs((prev) =>
        [...prev, ...fresh].sort(
          (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
        ),
      );
    };

    const poll = async () => {
      try {
        const results = await Promise.all(
          (['stdout', 'stderr', 'system'] as const).map((s) => {
            const params: Record<string, string> = { stream: s };
            const after = afterChunkRef.current[s];
            if (after !== undefined) params.after_chunk = String(after);
            return api
              .getJobLogs(publicId, params)
              .then((r) => (Array.isArray(r) ? (r as JobLog[]) : []));
          }),
        );
        if (!cancelled) add(results.flat());
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    const fallBackToPolling = () => {
      if (cancelled) return;
      setIsLive(false);
      poll();
      interval = setInterval(() => {
        if (TERMINAL_STATUSES.has(jobStatusRef.current ?? '')) {
          clearInterval(interval);
          return;
        }
        poll();
      }, 5000);
    };

    setIsLive(true);
    api
      .streamJobLogs(
        publicId,
        (chunk) => {
          if (cancelled) return;
          add([chunk as JobLog]);
          setIsLoading(false);
        },
        controller.signal,
      )
      .then(() => {
        if (!cancelled) {
          setIsLive(false);
          setIsLoading(false);
        }
      })
      .catch(fallBackToPolling);

    return () => {
      cancelled = true;
      controller.abort();
      if (interval) clearInterval(interval);
    };
  }, [publicId]); // jobStatus is tracked via a ref

  return { logs, isLoading, isLive };
}
