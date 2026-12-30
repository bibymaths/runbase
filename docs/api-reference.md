# API reference

The Runbase API is a REST service built with FastAPI. All endpoints return JSON. The OpenAPI spec is available at `/docs` (Swagger UI) and `/redoc` (ReDoc) when the server is running.

**Base URL:** `http://localhost:8000`

---

## Authentication

Every endpoint except `/health`, `/health/db` and `POST /auth/login` needs a
login: send `Authorization: Bearer <token>`. `AUTH_MODE` chooses how
([Deployment](deployment.md#authentication)).

| Response | When |
|---|---|
| `401` | no token, or an expired one (log in again) |
| `403` | an invalid token, an inactive user, or too low a role |

Roles: **user** (reads; submits jobs; cancels or retries their own jobs;
their own preferences) and **admin** (everything, including registering
tools, deleting artifacts, `/admin/*` and user accounts). Every write is
recorded in the `audit_logs` table with the user who made it.

### `POST /auth/login`

```json
{"username": "ada@example.org", "password": "correct horse battery"}
```

`email` is accepted in place of `username`. **Response `200`**:
`{"access_token": "…", "token_type": "bearer", "expires_in": 28800}`.
Wrong password, unknown or inactive user: `401`.

### `POST /auth/logout`

Tokens are not stored: the client forgets its token.

### `GET /auth/me`

`{"id": "…", "email": "ada@example.org", "display_name": null, "role": "user", "auth_mode": "jwt"}`

### Users (admin, `AUTH_MODE=jwt`)

```
GET   /admin/users              — list users
POST  /admin/users              — {"email", "password" (12+ characters), "role": "user"|"admin", "display_name"}
PATCH /admin/users/{user_id}    — any of display_name, role, is_active, password
```

In `single-user` and `none` mode they answer `409`: there are no accounts.

### `GET /admin/audit-logs` (admin)

Every write, newest first, as a page (`items`, `meta`). Filters: `action`,
`user_email`, `entity_type`, `entity_id`; `page` and `per_page` (up to 500).

---

## Health

### `GET /health`

Returns server health status.

**Response `200`**

```json
{
  "status": "ok"
}
```

---

## Tools

### `GET /tools`

List registered tools with pagination.

**Query parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `page` | int | `1` | Page number |
| `per_page` | int | `20` | Results per page |
| `active_only` | bool | `true` | Only return active tools |

**Response `200`**

```json
{
  "items": [
    {
      "id": "a1b2c3d4-...",
      "slug": "sequence-aligner",
      "name": "Sequence Aligner",
      "description": "Pairwise sequence alignment tool",
      "runtime_type": "python",
      "install_mode": "submodule",
      "version": "1.0.0",
      "is_active": true,
      "created_at": "2025-01-15T10:30:00Z"
    }
  ],
  "meta": {
    "total": 5,
    "page": 1,
    "per_page": 20,
    "total_pages": 1
  }
}
```

### `GET /tools/{slug}`

Get a single tool by its slug.

**Response `200`**

```json
{
  "id": "a1b2c3d4-...",
  "slug": "sequence-aligner",
  "name": "Sequence Aligner",
  "description": "Pairwise sequence alignment tool",
  "runtime_type": "python",
  "install_mode": "submodule",
  "source_reference": "./tools/examples/python-submodule",
  "entrypoint": "python -m aligner",
  "version": "1.0.0",
  "default_command_template": "python -m aligner --input ${input_file} --output ${workdir}/result.txt",
  "input_schema_json": {
    "type": "object",
    "properties": {
      "sequence_a": { "type": "string" },
      "sequence_b": { "type": "string" }
    }
  },
  "artifact_rules_json": ["*.txt", "*.json"],
  "resource_defaults_json": {
    "timeout_seconds": 300,
    "memory_mb": 512
  },
  "is_active": true,
  "created_at": "2025-01-15T10:30:00Z",
  "updated_at": "2025-01-15T10:30:00Z"
}
```

**Response `404`**

```json
{
  "code": "not_found",
  "detail": "Tool with slug 'unknown-tool' not found."
}
```

### `POST /tools`

Register a new tool.

**Request body**

```json
{
  "slug": "my-tool",
  "name": "My Tool",
  "runtime_type": "python",
  "install_mode": "pypi",
  "package_name": "my-tool-pkg",
  "entrypoint": "python -m my_tool",
  "input_schema_json": {},
  "artifact_rules_json": ["*.csv"]
}
```

**Response `201`** — the created tool object.

### `PATCH /tools/{slug}`

Update tool metadata. Only provided fields are changed.

### `DELETE /tools/{slug}`

Soft-delete a tool (sets `is_active = false`). Jobs referencing the tool are not affected.

### `GET /tools/{slug}/versions`

List all versions for a tool, newest first.

### `POST /tools/{slug}/versions`

Add a new version entry.

**Request body**

```json
{
  "version_label": "1.1.0",
  "command_template": "python -m my_tool --v2 --input ${input_file}",
  "compatibility_notes": "Breaking: new input format"
}
```

---

## Jobs

### `GET /jobs`

List jobs with pagination, filtering, and sorting.

**Query parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `page` | int | `1` | Page number |
| `per_page` | int | `20` | Results per page |
| `status` | string | | Filter by status |
| `tool_id` | string | | Filter by tool UUID |
| `sort` | string | `created_at` | Sort field |
| `order` | string | `desc` | Sort direction (`asc` or `desc`) |

**Response `200`**

```json
{
  "items": [
    {
      "id": "...",
      "public_id": "j_a1b2c3d4",
      "tool_id": "...",
      "status": "succeeded",
      "created_at": "2025-01-20T14:00:00Z",
      "started_at": "2025-01-20T14:00:05Z",
      "finished_at": "2025-01-20T14:02:30Z",
      "exit_code": 0,
      "retry_count": 0
    }
  ],
  "meta": {
    "total": 42,
    "page": 1,
    "per_page": 20,
    "total_pages": 3
  }
}
```

### `GET /jobs/stats`

What the dashboard charts, for any logged-in user. `days` (1–366, default
14, ending today in UTC) and `tool` (a slug) narrow it.

```json
{
  "days": 14,
  "per_day": [{"date": "2026-12-30", "counts": {"succeeded": 2, "failed": 1}}],
  "finished": 5,
  "success_rate": 0.6,
  "by_tool": [{"slug": "hello", "name": "Hello", "jobs": 5, "succeeded": 3,
               "median_seconds": 30.0, "mean_seconds": 32.0, "max_seconds": 60.0}],
  "queue": {"pending": 1, "queued": 0, "running": 1}
}
```

Counts are computed in the database; run times come from the latest 5000
finished jobs of the window.

### `GET /jobs/{public_id}`

Get full job detail.

### `POST /jobs`

Submit a new job.

**Request body**

```json
{
  "tool_slug": "sequence-aligner",
  "input_json": {
    "sequence_a": "ACGTACGT",
    "sequence_b": "ACGTAGGT"
  },
  "timeout_seconds": 600
}
```

**Response `201`**

```json
{
  "id": "...",
  "public_id": "j_x9y8z7w6",
  "tool_id": "...",
  "status": "pending",
  "created_at": "2025-01-20T15:00:00Z",
  "timeout_seconds": 600,
  "retry_count": 0
}
```


**Inputs are checked** against the tool's `input_schema_json` (JSON Schema,
2020-12 unless the schema names another `$schema`); a tool without one
accepts any inputs. A retry is checked against the tool's current schema.
Inputs that do not match get `422`, with each problem:

```json
{
  "code": "validation_error",
  "detail": "The inputs do not match the tool's input schema (1 problem(s)).",
  "errors": [{"path": "repeats", "message": "0 is less than the minimum of 1"}]
}
```

Registering or updating a tool whose `input_schema_json` is not a valid JSON
Schema gets `422` the same way.

### `POST /jobs/{public_id}/cancel`

Cancel a running or pending job.

**Response `200`**

```json
{
  "message": "Job cancelled."
}
```

**Response `409`** — if the job is already in a terminal state:

```json
{
  "code": "conflict",
  "detail": "Job is already in status 'succeeded' and cannot be cancelled."
}
```

### `POST /jobs/{public_id}/retry`

Retry a failed, cancelled, or timed-out job. Creates a new job cloned from the original.

**Response `201`** — the new job object.

### `GET /jobs/{public_id}/inputs`

Get input parameters for a job.

### `GET /jobs/{public_id}/results`

Get the result record for a completed job (or `null` if not yet available).

### `GET /jobs/{public_id}/artifacts`

List artifacts produced by a job.

### `GET /jobs/{public_id}/events`

List lifecycle events for a job.

### `GET /jobs/{public_id}/logs`

Retrieve log chunks with incremental polling support.

**Query parameters**

| Parameter | Type | Default | Description |
|---|---|---|---|
| `stream` | string | | Filter by stream type (`stdout`, `stderr`, `system`) |
| `after_chunk` | int | | Return only chunks after this index (for incremental polling) |

**Response `200`**

```json
[
  {
    "id": "...",
    "job_id": "...",
    "stream_type": "stdout",
    "chunk_index": 0,
    "content": "Processing input...\n",
    "created_at": "2025-01-20T14:00:06Z"
  },
  {
    "id": "...",
    "job_id": "...",
    "stream_type": "stdout",
    "chunk_index": 1,
    "content": "Alignment complete. Score: 42\n",
    "created_at": "2025-01-20T14:02:29Z"
  }
]
```

### `GET /jobs/{public_id}/logs/stream`

**Server-Sent Events** endpoint for real-time log streaming.

The endpoint sends log chunks as they arrive, with per-stream cursor tracking to avoid duplicates across poll cycles. The stream terminates with an `event: done` message when the job reaches a terminal state (`succeeded`, `failed`, `cancelled`, `timed_out`).

**Example SSE output**

```
data: {"stream_type": "stdout", "chunk_index": 0, "content": "Starting...\n"}

data: {"stream_type": "stdout", "chunk_index": 1, "content": "Processing...\n"}

data: {"stream_type": "stderr", "chunk_index": 0, "content": "Warning: low memory\n"}

event: done
data: {"status": "succeeded"}
```

---


Each new chunk is an SSE `data:` event with a `JobLogRead`; when the job has
finished, a last `event: done` carries its status (`{"status": "succeeded"}`).
`?stream=stdout&after_chunk=N` resumes one stream after chunk `N`. Browsers
read it with `fetch`, which can send `Authorization: Bearer`; `EventSource`
cannot. The web app's job page does this, and falls back to polling
`GET /jobs/{public_id}/logs` when the stream fails.

## Pipelines

Jobs can wait for each other. A job that waits stays `pending` until every job
it depends on has succeeded; then it runs, with each dependency's artifacts
copied into `${workdir}/inputs/<name>/` (the step's name, or the dependency's
public id). If a dependency fails, is cancelled or times out, the jobs after
it are cancelled, with the reason in their `failure_reason`. Waiting jobs
never take a worker's free slots.

### `POST /pipelines`

```json
{"steps": [
  {"name": "prepare", "tool_slug": "make-data", "input_json": {"n": 100}},
  {"name": "fit", "tool_slug": "fit-model", "after": ["prepare"],
   "input_json": {"data": "inputs/prepare/data.csv"}},
  {"name": "report", "tool_slug": "report", "after": ["prepare", "fit"]}
]}
```

Checked before any job is made: unique step names, steps that exist in
`after`, no cycle, and each step's inputs against its tool's schema.
**Response `201`**: `{"jobs": {"prepare": "1a2b3c4d", "fit": "…", "report": "…"}}`.

### `depends_on` on `POST /jobs`

`{"tool_slug": "fit-model", "depends_on": ["1a2b3c4d"]}`: the job waits for
those jobs, which must exist (`404`) and be the caller's own (`403`, admins
excepted). It can only name jobs that already exist, so it cannot make a
cycle.

### `GET /jobs/{public_id}/ro-crate`

A finished job's provenance as a zip [RO-Crate](https://www.researchobject.org/ro-crate/)
(RO-Crate 1.1, the [Process Run Crate](https://w3id.org/ro/wfrun/process/0.5)
profile): `ro-crate-metadata.json`, the outputs in `outputs/` and the logs in
`logs/`. The metadata describes the run (a `CreateAction`): the tool and its
version, the environment's lock file hash (env-script tools), each input, each
output with its SHA-256, the start and end times, whether it succeeded (and
the error if not) and who ran it. `RO_CRATE_LICENSE` sets the crate's licence.
A job that has not finished gets `409`. The job page offers it as "Download
provenance".

To archive or cite a run, deposit the zip as it is: Zenodo and WorkflowHub
accept RO-Crates, and the metadata travels with the files. The crates pass
the RO-Crate validator (`rocrate-validator validate -p process-run-crate-0.5`).

### `GET /jobs/{public_id}/dependencies`

`{"depends_on": [{"alias": "prepare", "job": {…}}], "needed_by": [{…}]}`

---

## Sweeps

A sweep runs one tool over a grid of inputs as a group of jobs. Any logged-in
user can start one; its owner (or an admin) cancels or retries it.

### `POST /sweeps`

```json
{
  "tool_slug": "example-env-script",
  "name": "values by label",
  "inputs": {"label": "run"},
  "grid": {"values": ["1,2,3", "4,5,6"], "label": ["a", "b"]}
}
```

`inputs` go to every job; `grid` adds one value of each input, one job per
combination (here 4). Instead of `grid`, `input_sets` lists each job's
inputs. Every job's inputs are checked against the tool's schema first; one
failure is `422` with each problem's path (e.g. `grid.2.values`), and no job
is created. `MAX_SWEEP_SIZE` (default 1000) limits the number of jobs.
**Response `201`**: the sweep, with `total` and `counts` by status.

### `GET /sweeps`, `GET /sweeps/{public_id}`

The sweeps, newest first; one sweep with what was asked for (`spec_json`)
and its jobs.

### `POST /sweeps/{public_id}/cancel`, `POST /sweeps/{public_id}/retry`

Cancel the sweep's waiting and running jobs; retry each failed, cancelled or
timed-out job once (the new jobs join the sweep). They answer with the
number of jobs: `{"cancelled": 3}`, `{"retried": 2}`.

---

## Artifacts

### `GET /artifacts/{artifact_id}`

Get artifact metadata.

### `GET /artifacts/{artifact_id}/download`

Download the artifact file. Returns the file with appropriate `Content-Type` and `Content-Disposition` headers.

### `DELETE /artifacts/{artifact_id}`

Delete an artifact and its backing file.

---

## Admin

### `GET /admin/health`

Detailed system health including database connectivity and storage status.

### `GET /admin/queue-depth`

Number of pending and running jobs.

### `GET /admin/failed-jobs`

List recently failed jobs.

### `GET /admin/stats`

System statistics.

### `POST /admin/requeue-failed`

Re-enqueue all failed jobs that have remaining retry budget.

### `GET /admin/settings`

Current application settings.

---

## User preferences

### `GET /preferences`

Get current user's UI preferences. With nothing saved, the defaults
(`system`, `turquoise`, particles on) with `"id": null`.

**Response `200`**

```json
{
  "theme": "dark",
  "accent_color": "turquoise",
  "particles_enabled": true
}
```

### `PUT /preferences`

Update user preferences. Fields left out, or `null`, keep their value.

**Request body**

```json
{
  "theme": "dark",
  "accent_color": "blue",
  "particles_enabled": false
}
```

### `DELETE /preferences`

Reset preferences to defaults.

---

## Pagination

All list endpoints use offset-based pagination with a consistent envelope:

```json
{
  "items": [ ... ],
  "meta": {
    "total": 100,
    "page": 2,
    "per_page": 20,
    "total_pages": 5
  }
}
```

The `total` count is computed from an un-ordered query to avoid unnecessary `ORDER BY` in the count subquery.

---

## Error responses

The API uses two error shapes depending on the error source.

**Domain errors** (`AppError` subclasses) return both a machine-readable `code` and a human-readable `detail`:

```json
{
  "code": "conflict",
  "detail": "Job is already in status 'succeeded' and cannot be cancelled."
}
```

**HTTP errors** raised via FastAPI's `HTTPException` (used for common 404s on tools and jobs) return only `detail`:

```json
{
  "detail": "Job not found."
}
```

| HTTP status | Shape | When |
|---|---|---|
| 400 | `{detail}` | Malformed request (FastAPI validation) |
| 401 | `{code, detail}` | Missing or invalid credentials (`AuthenticationError`) |
| 403 | `{code, detail}` | Insufficient permissions (`AuthorizationError`) |
| 404 | `{detail}` | Resource not found (HTTPException in routes) |
| 409 | `{code, detail}` | Invalid state transition (`ConflictError`) |
| 422 | `{code, detail}` | Domain validation failure (`DomainValidationError`) |
| 500 | `{code, detail}` | Storage failure (`StorageError`) |
| 503 | `{code, detail}` | Backend unavailable (`ServiceUnavailableError`) |
