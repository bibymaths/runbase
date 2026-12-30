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

/** Download a file from the API with the login token, then save it under a name. */
async function downloadFile(path: string, fileName: string): Promise<void> {
  const blob = await (await request(path)).blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}

/** A finished job's provenance as an RO-Crate zip. */
const downloadRoCrate = (publicId: string) =>
  downloadFile(`/jobs/${publicId}/ro-crate`, `${publicId}-ro-crate.zip`);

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

/**
 * Follow a job's output as it arrives (GET /jobs/{id}/logs/stream, Server-Sent
 * Events). Read with fetch, which can send the login token; EventSource
 * cannot. Calls onChunk for every log chunk, from the first; resolves with the
 * job's final status when the job ends. Rejects on an error or when `signal`
 * aborts.
 */
async function streamJobLogs(
  publicId: string,
  onChunk: (chunk: unknown) => void,
  signal?: AbortSignal,
): Promise<string | undefined> {
  const res = await request(`/jobs/${publicId}/logs/stream`, {
    headers: { Accept: 'text/event-stream' },
    signal,
  });
  if (!res.body) throw new Error('This browser cannot read a stream.');
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return undefined;
    buffer += value;
    let end: number;
    while ((end = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      let event = 'message';
      let data = '';
      for (const line of block.split('\n')) {
        if (line.startsWith('event: ')) event = line.slice(7);
        else if (line.startsWith('data: ')) data += line.slice(6);
      }
      const parsed = data ? JSON.parse(data) : {};
      if (event === 'done') return (parsed as { status?: string }).status;
      if (event === 'error') throw new Error((parsed as { detail?: string }).detail ?? 'Stream error');
      onChunk(parsed);
    }
  }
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
  getJobDependencies: (publicId: string) => fetchApi<unknown>(`/jobs/${publicId}/dependencies`),
  createPipeline: (data: Record<string, unknown>) => fetchApi<unknown>('/pipelines', { method: 'POST', body: JSON.stringify(data) }),
  downloadArtifact,
  downloadRoCrate,
  streamJobLogs,
  getPreferences: () => fetchApi<unknown>('/preferences'),
  updatePreferences: (data: Record<string, unknown>) => fetchApi<unknown>('/preferences', { method: 'PUT', body: JSON.stringify(data) }),
  requeueFailedJobs: () => fetchApi<unknown>('/admin/requeue-failed', { method: 'POST' }),
  getAdminHealth: () => fetchApi<unknown>('/admin/health'),
  getQueueDepth: () => fetchApi<unknown>('/admin/queue-depth'),
  login,
  logout: () => fetchApi<unknown>('/auth/logout', { method: 'POST' }),
  getMe: () => fetchApi<unknown>('/auth/me'),
  getHealth: () => fetchApi<unknown>('/health'),
  // Sweeps: one tool over a grid of inputs.
  getSweeps: () => fetchApi<unknown>('/sweeps?per_page=50'),
  getSweep: (id: string) => fetchApi<unknown>(`/sweeps/${id}`),
  createSweep: (data: Record<string, unknown>) => fetchApi<unknown>('/sweeps', { method: 'POST', body: JSON.stringify(data) }),
  cancelSweep: (id: string) => fetchApi<unknown>(`/sweeps/${id}/cancel`, { method: 'POST' }),
  retrySweep: (id: string) => fetchApi<unknown>(`/sweeps/${id}/retry`, { method: 'POST' }),
  getJobStats: (params?: Record<string, string>) => { const qs = params ? new URLSearchParams(params).toString() : ''; return fetchApi<unknown>(`/jobs/stats${qs ? '?' + qs : ''}`); },
  // Admin: tools, users and the audit log.
  getAllTools: () => fetchApi<unknown>('/tools?active_only=false&per_page=100'),
  createTool: (data: Record<string, unknown>) => fetchApi<unknown>('/tools', { method: 'POST', body: JSON.stringify(data) }),
  updateTool: (slug: string, data: Record<string, unknown>) => fetchApi<unknown>(`/tools/${slug}`, { method: 'PATCH', body: JSON.stringify(data) }),
  listUsers: () => fetchApi<unknown>('/admin/users'),
  createUser: (data: { email: string; password: string; role: string; display_name?: string }) => fetchApi<unknown>('/admin/users', { method: 'POST', body: JSON.stringify(data) }),
  updateUser: (id: string, data: Record<string, unknown>) => fetchApi<unknown>(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  getAuditLogs: (params?: Record<string, string>) => { const qs = params ? new URLSearchParams(params).toString() : ''; return fetchApi<unknown>(`/admin/audit-logs${qs ? '?' + qs : ''}`); },
};
