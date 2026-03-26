'use client';
import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';

export function useTools(page = 1) {
  return useQuery({ queryKey: ['tools', page], queryFn: () => api.getTools(page) });
}
export function useTool(slug: string) {
  return useQuery({ queryKey: ['tool', slug], queryFn: () => api.getTool(slug), enabled: !!slug });
}
