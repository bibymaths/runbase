'use client';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';

export function usePreferences() {
  return useQuery({ queryKey: ['preferences'], queryFn: api.getPreferences, retry: false });
}
export function useUpdatePreferences() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: api.updatePreferences, onSuccess: () => qc.invalidateQueries({ queryKey: ['preferences'] }) });
}
