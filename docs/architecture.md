# Architecture

Runbase follows a layered architecture with clear separation between the API surface, business logic, execution engine, and storage.

---

## System overview

```mermaid
graph TB
    Browser["Browser<br/>(web app, a token in local storage)"]

    subgraph API["API (FastAPI, apps/api)"]
        ROUTES["Routes<br/>login and roles on every route"]
        SERVICES["Services<br/>jobs, tools, input checks, audit log"]
    end

    subgraph Worker["Worker (python -m app.workers)"]
        SCHED["Scheduler<br/>local thread pool, or SLURM"]
        RUNNERS["Runner for the tool<br/>(registry: pypi, submodule, binary, env-script)"]
        HOOKS["After-job hooks"]
    end

    DB[("Database<br/>SQLite file or PostgreSQL")]
    WORK["Working folders<br/>(ARTIFACT_STORAGE_ROOT, local)"]
    STORE["Artifact storage<br/>local files or S3"]
    SLURM["SLURM cluster<br/>(sbatch, squeue, sacct, scancel)"]

    Browser -->|"HTTP + Bearer token, log stream"| ROUTES
    ROUTES --> SERVICES --> DB
    SERVICES -->|downloads| STORE
    SCHED -->|"polls pending jobs"| DB
    SCHED --> RUNNERS
    SCHED -.->|"SCHEDULER=slurm"| SLURM
    RUNNERS -->|"runs the command, no shell"| WORK
    RUNNERS -->|"logs, status, result"| DB
    RUNNERS -->|"kept outputs"| STORE
    RUNNERS --> HOOKS
```

The API never runs a tool: it records the job, and a worker process (or
SLURM, through the worker) runs it. Both share the database and the storage.

---

## Component layers

### Routes (`app/api/routes/`)

FastAPI router modules that handle HTTP concerns: request parsing, pagination parameters, response serialization. Routes delegate all logic to the service layer.

| Route module | Prefix | Responsibility |
|---|---|---|
| `health.py` | `/health` | Liveness check |
| `auth.py` | `/auth` | Login, logout, session |
| `tools.py` | `/tools` | Tool CRUD and version management |
| `jobs.py` | `/jobs` | Job submission, status, logs, events, artifacts |
| `artifacts.py` | `/artifacts` | Artifact metadata and download |
| `admin.py` | `/admin` | Queue depth, requeue failed jobs, system health |
| `preferences.py` | `/preferences` | User preference CRUD |

### Services (`app/services/`)

Stateless functions that accept a SQLAlchemy `Session` as the first argument. Services enforce business rules, manage state transitions, and orchestrate side effects.

| Service | Key operations |
|---|---|
| `job_service` | `submit_job()`, `transition_status()`, `cancel_job()`, `retry_job()`, `record_result()` |
| `tool_service` | `create_tool()`, `get_tool_by_slug()`, `list_tools()`, `update_tool()`, `delete_tool()` |
| `artifact_service` | Artifact storage and metadata management |
| `log_service` | `append_log()`, log retrieval by stream type |

### Repositories (`app/repositories/`)

Thin data-access wrappers around SQLAlchemy queries. Each repository provides typed query methods for a specific domain model.

- `BaseRepository` — generic CRUD operations
- `ToolRepository`, `JobRepository`, `UserRepository`, `ArtifactRepository`, `SettingsRepository`

### Runners (`app/runners/`)

Execution backends that implement the `BaseRunner` template-method pattern. Each runner knows how to prepare a working directory, render a command, execute a subprocess, and collect output artifacts.

See [Execution Backend](execution-backend.md) for the full runner lifecycle.

### Schedulers (`app/schedulers/`)

Job dispatch orchestrators. The local scheduler uses a `ThreadPoolExecutor`; the SLURM scheduler submits jobs with `sbatch` and follows them with `squeue` and `sacct` (`SCHEDULER=slurm`).

See [Execution Backend](execution-backend.md) for scheduler details.

---

## Request flow

A job from submission to its outputs:

```mermaid
sequenceDiagram
    participant Client
    participant API as API (routes, services)
    participant DB
    participant Worker as Worker (scheduler)
    participant Runner as Runner for the tool
    participant Store as Storage

    Client->>API: POST /jobs {tool_slug, input_json}<br/>Authorization: Bearer
    API->>API: check the token and role (user)
    API->>API: check input_json against the tool's input schema
    API->>DB: job (pending), inputs, event, audit row
    API-->>Client: 201 Created

    Note over Worker: the poll loop finds the pending job
    Worker->>DB: pending → queued
    Worker->>Runner: runner_for(tool).run(job)
    Runner->>DB: queued → running
    Runner->>Runner: prepare the working folder, render the command,<br/>record the environment (env-script: lock hash)
    Runner->>Runner: run it: sanitised environment, limits, timeout
    Runner->>DB: log chunks (stdout, stderr), as they come
    Runner->>Store: kept outputs (artifact rules)
    Runner->>DB: succeeded / failed / timed_out, result
    Runner->>Runner: after-job hooks (events on the job)
    Client->>API: GET /jobs/{id}/logs/stream
    API-->>Client: log chunks, then "done"
```

---

## Error model

All domain errors inherit from `AppError` and carry both a machine-readable `code` and a human-readable `detail` field.

| Exception | HTTP status | Code |
|---|---|---|
| `NotFoundError` | 404 | `not_found` |
| `DomainValidationError` | 422 | `validation_error` |
| `ConflictError` | 409 | `conflict` |
| `StorageError` | 500 | `storage_error` |
| `ServiceUnavailableError` | 503 | `service_unavailable` |
| `AuthenticationError` | 401 | `authentication_error` |
| `AuthorizationError` | 403 | `authorization_error` |

Error responses are JSON:

```json
{
  "code": "not_found",
  "detail": "Job with public_id 'abc123' not found."
}
```

---

## Key design decisions

**Stateless services.**
Services are plain functions, not classes with state. This keeps them testable and composable.

**Repository pattern.**
Queries are isolated in repository modules so that services never build raw SQLAlchemy queries directly.

**Template-method runners.**
`BaseRunner.run()` handles the full execution lifecycle — status transitions, log streaming, timeout enforcement, artifact collection — while subclasses only override the parts that differ.

**Thread-safe log streaming.**
Reader threads push log chunks into a `queue.Queue`; the main thread drains the queue after subprocess exit. No SQLAlchemy session is shared across threads.

**SSE for live logs.**
The `/jobs/{id}/logs/stream` endpoint uses an async generator that polls the database with per-stream cursors, sending new chunks as Server-Sent Events until the job reaches a terminal state.
