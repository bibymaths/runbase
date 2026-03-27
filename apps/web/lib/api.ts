const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `API error: ${res.status}`);
  }
  return res.json();
}

export const api = {
  getTools: (page = 1, pageSize = 20) => fetchApi<unknown>(`/tools?page=${page}&per_page=${pageSize}`),
  getTool: (slug: string) => fetchApi<unknown>(`/tools/${slug}`),
  getToolVersions: (slug: string) => fetchApi<unknown>(`/tools/${slug}/versions`),
  getJobs: (params?: Record<string, string>) => { const qs = params ? new URLSearchParams(params).toString() : ''; return fetchApi<unknown>(`/jobs${qs ? '?' + qs : ''}`); },
  getJob: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}`),
  submitJob: (data: { tool_slug: string; input_json?: Record<string, unknown> }) => fetchApi<unknown>('/jobs', { method: 'POST', body: JSON.stringify(data) }),
  cancelJob: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/cancel`, { method: 'POST' }),
  retryJob: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/retry`, { method: 'POST' }),
  getJobInputs: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/inputs`),
  getJobResults: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/results`),
  getJobArtifacts: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/artifacts`),
  getJobLogs: (publicId: string, params?: Record<string, string>) => { const qs = params ? new URLSearchParams(params).toString() : ''; return fetchApi<unknown>(`/jobs/${publicId}/logs${qs ? '?' + qs : ''}`); },
  getJobEvents: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/events`),
  artifactDownloadUrl: (artifactId: string) => `${API_URL}/artifacts/${artifactId}/download`,
  getPreferences: () => fetchApi<unknown>('/preferences'),
  updatePreferences: (data: Record<string, unknown>) => fetchApi<unknown>('/preferences', { method: 'PUT', body: JSON.stringify(data) }),
  requeueFailedJobs: () => fetchApi<unknown>('/admin/requeue-failed', { method: 'POST' }),
  getAdminHealth: () => fetchApi<unknown>('/admin/health'),
  getQueueDepth: () => fetchApi<unknown>('/admin/queue-depth'),
  login: (email: string, password: string) => fetchApi<unknown>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: () => fetchApi<unknown>('/auth/logout', { method: 'POST' }),
  getMe: () => fetchApi<unknown>('/auth/me'),
  getHealth: () => fetchApi<unknown>('/health'),
};
