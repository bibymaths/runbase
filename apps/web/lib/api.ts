import { getToken, redirectToLogin, setToken } from "./auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

function authHeaders(): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(path: string, options?: RequestInit): Promise<Response> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...authHeaders(), ...options?.headers },
  });
  // No token, or an expired one: log in again. (403 means a known user lacks the role.)
  if (res.status === 401 && path !== '/auth/login') redirectToLogin();
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `API error: ${res.status}`);
  }
  return res;
}

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  return (await request(path, options)).json();
}

/** Download an artifact with the login token, then save it under its name. */
async function downloadArtifact(artifactId: string, fileName: string): Promise<void> {
  const blob = await (await request(`/artifacts/${artifactId}/download`)).blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

async function login(username: string, password: string): Promise<void> {
  const body = await fetchApi<{ access_token: string }>('/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
  setToken(body.access_token);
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
  downloadArtifact,
  getPreferences: () => fetchApi<unknown>('/preferences'),
  updatePreferences: (data: Record<string, unknown>) => fetchApi<unknown>('/preferences', { method: 'PUT', body: JSON.stringify(data) }),
  requeueFailedJobs: () => fetchApi<unknown>('/admin/requeue-failed', { method: 'POST' }),
  getAdminHealth: () => fetchApi<unknown>('/admin/health'),
  getQueueDepth: () => fetchApi<unknown>('/admin/queue-depth'),
  login,
  logout: () => fetchApi<unknown>('/auth/logout', { method: 'POST' }),
  getMe: () => fetchApi<unknown>('/auth/me'),
  getHealth: () => fetchApi<unknown>('/health'),
};
