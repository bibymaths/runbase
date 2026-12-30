# Architecture

Runbase follows a layered architecture with clear separation between the API surface, business logic, execution engine, and storage.

---

## System overview

```mermaid
graph TB
    subgraph Frontend
        WEB[Next.js App]
    end

    subgraph API["FastAPI Backend"]
        ROUTES[Routes]
        SERVICES[Services]
        REPOS[Repositories]
        RUNNERS[Runners]
        SCHED[Scheduler]
    end

    subgraph Storage
        PG[(PostgreSQL)]
        FS[Local filesystem]
    end

    WEB -->|HTTP / SSE| ROUTES
    ROUTES --> SERVICES
    SERVICES --> REPOS
    REPOS --> PG
    SERVICES --> RUNNERS
    RUNNERS --> FS
    SCHED --> RUNNERS
    SCHED --> SERVICES
```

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

A typical job submission follows this path:

```mermaid
sequenceDiagram
    participant Client
    participant Routes
    participant JobService
    participant Scheduler
    participant Runner
    participant DB

    Client->>Routes: POST /jobs {tool_slug, input_json}
    Routes->>JobService: submit_job(db, tool_slug, input_json)
    JobService->>DB: Create Job + JobInput + JobEvent
    JobService-->>Routes: Job (status=pending)
    Routes-->>Client: 201 Created

    Note over Scheduler: Poll loop picks up pending job

    Scheduler->>JobService: transition_status(job, "queued")
    Scheduler->>Runner: execute(job_id, db_url)
    Runner->>JobService: transition_status(job, "running")
    Runner->>Runner: Subprocess execution
    Runner->>DB: Write JobLog chunks (stdout/stderr)
    Runner->>DB: Collect artifacts
    Runner->>JobService: transition_status(job, "succeeded")
    Runner->>JobService: record_result(job, summary, metrics)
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
