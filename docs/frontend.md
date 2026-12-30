# Frontend

The Runbase frontend is a Next.js 16 application (React 19) using the App Router, TypeScript, Tailwind CSS, and TanStack libraries for data fetching and tables.

---

## Tech stack

| Library | Version | Purpose |
|---|---|---|
| Next.js | 16.5.3 | React framework with App Router |
| React | 19.3.1 | UI library |
| TypeScript | 6.0 | Type safety |
| Tailwind CSS | 3.x | Utility-first styling |
| @tanstack/react-query | 5.40.0 | Server state management |
| @tanstack/react-table | 8.17.3 | Headless table primitives |
| lucide-react | — | Icon library |
| next-themes | — | Dark mode support |
| sonner | — | Toast notifications |
| date-fns | — | Date formatting |

---

## Pages

### `/` — Home

Landing page with hero section, module navigation cards, and CTA buttons linking to the dashboard and job submission.

### `/dashboard` — Dashboard

The jobs at a glance, from `GET /jobs/stats`: what is waiting and running,
the success rate and the number of finished jobs over 14 days, a chart of
jobs per day stacked by status, and the median run time of each tool. The
charts are SVG and CSS (`components/charts/job-charts.tsx`), coloured by the
theme, so they follow dark mode; they refresh every 30 seconds.

### `/jobs` — Job list

Paginated, filterable job table with status badges and sorting. Uses TanStack Table for column management and TanStack Query for data fetching.

### `/jobs/new` — Submit job

Job submission form. The user selects a tool and provides input parameters (rendered from the tool's `input_schema_json`). Submits via `POST /jobs`.

### `/jobs/[id]` — Job detail

Full job view with:

- **Status** — current status with badge
- **Metadata** — timestamps, exit code, retry count, runner host
- **Inputs** — submitted input parameters
- **Results** — summary, metrics, and structured result data
- **Logs** — stdout/stderr with incremental polling via `useIncrementalLogs()`
- **Events** — lifecycle event timeline
- **Artifacts** — output files with download links

### `/tools` — Tool list

Browse registered tools. Filterable by active status.

### `/tools/[slug]` — Tool detail

Tool metadata, input/output schemas, artifact rules, resource defaults, and version history.

### `/login` — Login

Authentication form (stub).

### `/jobs/[id]` — Dependencies

A job that waits for others, or that others wait for, shows both lists under
its times: "Waits for" (with the `inputs/<name>/` folder each one's outputs go
to) and "Then".

### `/sweeps` — Sweeps

The sweeps with a progress bar each. `/sweeps/new` starts one: a tool, the
inputs every job gets, and a grid of values, with the number of jobs it will
start. `/sweeps/[id]` shows what was asked for, the progress and the jobs,
with "Cancel waiting" and "Retry failed".

### `/admin` — Admin panel

Queue depth, system health, failed job management, and requeue actions.


The admin pages share one frame (`components/admin/admin-shell.tsx`): a tab
bar, and the page only for admins; anyone else sees who they are logged in
as and that the page is for admins.

### `/admin/tools` — Tools

Register a tool by pasting its `tool.json` (`POST /tools`), and edit what
`PATCH /tools/{slug}` changes: name, version, description, command template
and input schema. Deactivate or reactivate a tool.

![The admin tools page: a tool.json to paste and register, and the registered tools with Edit and Deactivate](assets/screenshots/admin-tools.png)

### `/admin/users` — Users

`AUTH_MODE=jwt` only: create a user (email, a password of 12+ characters, a
role), change a role, deactivate or reactivate. Admins cannot demote or
deactivate themselves here.

### `/admin/audit` — Audit log

Every write, newest first (`GET /admin/audit-logs`), filtered by action or
user, 50 a page.

![The audit log: when, who and with which role, the action, the record, and the detail](assets/screenshots/audit-log.png)

### `/settings` — User settings

UI preferences: theme selection, accent color, and particles toggle.

---

## Component library

### UI components (`components/ui/`)

| Component | File | Purpose |
|---|---|---|
| Button | `button.tsx` | Primary action button with variants |
| Input | `input.tsx` | Text input field |
| StatusBadge | `status-badge.tsx` | Color-coded job status display |
| DataTable | `data-table.tsx` | TanStack React Table wrapper with sorting and filtering |
| Pagination | `pagination.tsx` | Page navigation controls |
| FilterButton | `filter-button.tsx` | Filter toggle UI |
| Skeleton | `skeleton.tsx` | Loading skeleton placeholders (`Skeleton`, `SkeletonCard`, `SkeletonTable`) |
| ParticlesBg | `particles-bg.tsx` | Canvas-based animated particle background |
| ParticlesConditional | `particles-conditional.tsx` | Conditionally renders particles based on user preferences |
| ThemeToggle | `theme-toggle.tsx` | Light/dark mode switch |

### Providers (`components/providers/`)

- **NotificationContext** — Sonner toast notification system

---

## Data fetching

### API client (`lib/api.ts`)

A typed wrapper around `fetch` that handles JSON serialization, error extraction, and base URL configuration.

```typescript
const api = {
  // Tools (3)
  getTools, getTool, getToolVersions,
  // Jobs (9)
  getJobs, getJob, submitJob, cancelJob, retryJob,
  getJobInputs, getJobResults, getJobArtifacts, getJobLogs, getJobEvents,
  // Artifacts (1)
  artifactDownloadUrl,
  // Preferences (2)
  getPreferences, updatePreferences,
  // Admin (3)
  requeueFailedJobs, getAdminHealth, getQueueDepth,
  // Auth (3)
  login, logout, getMe,
  // Health (1)
  getHealth,
};
```

The base URL is set by `NEXT_PUBLIC_API_URL`, read from `infra/.env` (or the environment) at build time.

### React Query hooks (`hooks/`)

| Hook file | Hooks provided |
|---|---|
| `use-jobs.ts` | `useJobs()`, `useJob()`, `useSubmitJob()`, `useCancelJob()`, `useRetryJob()`, `useJobLogs()`, `useIncrementalLogs()` |
| `use-tools.ts` | `useTools()`, `useTool()`, `useToolVersions()` |
| `use-preferences.ts` | `usePreferences()`, `useUpdatePreferences()` |

### Incremental log polling

`useIncrementalLogs(publicId)` implements smart incremental polling:

1. Tracks the latest `chunk_index` per stream type.
2. On each poll, requests only chunks after the last known index via `after_chunk`.
3. Appends new chunks to the accumulated log state.
4. Stops polling when the job reaches a terminal status.

This avoids re-fetching the entire log history on each poll cycle.

---

## TypeScript types (`types/index.ts`)

Key interfaces:

```typescript
type JobStatus = 'pending' | 'queued' | 'running' | 'succeeded'
                | 'failed' | 'cancelled' | 'timed_out';

interface Tool {
  id: string; slug: string; name: string; description: string;
  runtime_type: string; install_mode: string; version: string;
  input_schema_json: object; is_active: boolean; created_at: string;
}

interface Job {
  id: string; public_id: string; tool_id: string; status: JobStatus;
  created_at: string; started_at?: string; finished_at?: string;
  timeout_seconds?: number; retry_count: number; exit_code?: number;
  failure_reason?: string; tool?: Tool;
}

interface Artifact {
  id: string; job_id: string; category: string;
  logical_name: string; file_name: string; mime_type: string;
  size_bytes: number; is_primary: boolean; created_at: string;
}

interface PageResponse<T> {
  items: T[];
  meta: { total: number; page: number; per_page: number; total_pages: number };
}
```

---

## Layout

The root layout (`app/layout.tsx`) provides:

- **Navigation bar** — links to Dashboard, Jobs, Tools, Settings, Admin
- **Theme toggle** — light/dark mode via `next-themes`
- **Particle background** — conditional canvas animation
- **Content container** — max-width centered main area

---

## Build and development

```bash
# From the repository root (npm workspaces: packages/ui and apps/web)
npm ci

# Set API URL

# Development server
npm run dev          # http://localhost:3000

# Production build
npm run build

# Type checking
npm run typecheck

# Linting
npm run lint
```
