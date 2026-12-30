export type JobStatus = 'pending' | 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled' | 'timed_out';

export interface Tool {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  runtime_type: string; // python, cpp, rust, go, java, r, julia, ...
  interpreter?: 'python' | 'Rscript' | 'julia' | null;
  install_mode: 'submodule' | 'pypi' | 'binary' | 'env-script' | 'executable' | string;
  version: string | null;
  input_schema_json: Record<string, unknown> | null;
  is_active: boolean;
  created_at: string;
}

export interface Job {
  id: string;
  public_id: string;
  user_id: string | null;
  tool_id: string;
  status: JobStatus;
  submit_source: string | null;
  created_at: string;
  queued_at: string | null;
  started_at: string | null;
  finished_at: string | null;
  cancelled_at: string | null;
  timeout_seconds: number | null;
  retry_count: number;
  exit_code: number | null;
  failure_reason: string | null;
  scheduler_name: string | null;
  runner_host: string | null;
  seashells_session_url: string | null;
  tool?: Tool;
}

export interface JobInput { id: string; job_id: string; input_json: Record<string, unknown> | null; normalized_cli_args_json: Record<string, unknown> | null; created_at: string; }
export interface JobEvent { id: string; job_id: string; level: string; event_type: string; message: string | null; payload_json: Record<string, unknown> | null; created_at: string; }
export interface JobLog { id: string; job_id: string; stream_type: 'stdout' | 'stderr' | 'system'; chunk_index: number; content: string; created_at: string; }
export interface JobResult { id: string; job_id: string; summary_json: Record<string, unknown> | null; metrics_json: Record<string, unknown> | null; result_json: Record<string, unknown> | null; completed_successfully: boolean; created_at: string; }
export interface Artifact { id: string; job_id: string; category: string | null; logical_name: string; file_name: string; mime_type: string | null; size_bytes: number; is_primary: boolean; created_at: string; }
export interface UserPreference { theme: 'light' | 'dark' | 'system'; accent_color: string; particles_enabled: boolean; }
export interface PageMeta { total: number; page: number; per_page: number; total_pages: number; }
export interface PageResponse<T> { items: T[]; meta: PageMeta; }

export interface Me { id: string; email: string; display_name: string | null; role: 'user' | 'admin'; auth_mode: 'jwt' | 'single-user' | 'none'; }
export interface AdminUser { id: string; email: string; display_name: string | null; role: 'user' | 'admin'; is_active: boolean; created_at: string | null; }
export interface AuditLog { id: string; created_at: string | null; user_email: string; user_role: string; action: string; entity_type: string | null; entity_id: string | null; detail_json: Record<string, unknown> | null; }
export interface Sweep { id: string; public_id: string; name: string | null; tool_slug: string; user_id: string | null; created_at: string | null; total: number; counts: Partial<Record<JobStatus, number>>; }
export interface SweepDetail extends Sweep { spec_json: Record<string, unknown> | null; jobs: Job[]; }
