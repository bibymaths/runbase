# Data Model

AlgoCell uses PostgreSQL 16 with 11 tables organized around two core domains: **tool management** and **job execution**.

---

## Entity-relationship diagram

```mermaid
erDiagram
    users ||--o{ jobs : submits
    users ||--o| user_preferences : has
    tools ||--o{ tool_versions : has
    tools ||--o{ jobs : runs
    jobs ||--o| job_inputs : has
    jobs ||--o{ job_events : produces
    jobs ||--o{ job_logs : produces
    jobs ||--o| job_results : produces
    jobs ||--o{ artifacts : produces

    users {
        uuid id PK
        varchar email UK
        text hashed_password
        varchar display_name
        varchar role
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    tools {
        uuid id PK
        varchar slug UK
        varchar name
        text description
        varchar runtime_type
        varchar install_mode
        jsonb input_schema_json
        jsonb output_schema_json
        jsonb artifact_rules_json
        jsonb resource_defaults_json
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    tool_versions {
        uuid id PK
        uuid tool_id FK
        varchar version_label
        jsonb install_manifest_json
        text command_template
        text compatibility_notes
        timestamptz created_at
    }

    jobs {
        uuid id PK
        varchar public_id UK
        uuid user_id FK
        uuid tool_id FK
        varchar status
        timestamptz created_at
        timestamptz queued_at
        timestamptz started_at
        timestamptz finished_at
        int timeout_seconds
        int retry_count
        int exit_code
        text failure_reason
    }

    job_inputs {
        uuid id PK
        uuid job_id FK
        jsonb input_json
        jsonb normalized_cli_args_json
        jsonb uploaded_input_manifest_json
    }

    job_events {
        uuid id PK
        uuid job_id FK
        varchar level
        varchar event_type
        text message
        jsonb payload_json
    }

    job_logs {
        uuid id PK
        uuid job_id FK
        varchar stream_type
        int chunk_index
        text content
    }

    job_results {
        uuid id PK
        uuid job_id FK
        jsonb summary_json
        jsonb metrics_json
        jsonb result_json
        boolean completed_successfully
    }

    artifacts {
        uuid id PK
        uuid job_id FK
        varchar category
        varchar logical_name
        varchar storage_backend
        text storage_key
        varchar file_name
        varchar mime_type
        bigint size_bytes
        varchar sha256
        boolean is_primary
    }

    user_preferences {
        uuid id PK
        uuid user_id FK
        varchar theme
        varchar accent_color
        boolean particles_enabled
    }
```

---

## Table reference

### users

Registered platform users with role-based access.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK, default `uuid_generate_v4()` |
| `email` | VARCHAR(320) | NOT NULL, UNIQUE |
| `hashed_password` | TEXT | NOT NULL |
| `display_name` | VARCHAR(200) | |
| `role` | VARCHAR(10) | NOT NULL, CHECK `(admin, user, viewer)`, default `user` |
| `is_active` | BOOLEAN | NOT NULL, default `TRUE` |
| `created_at` | TIMESTAMPTZ | NOT NULL, default `now()` |
| `updated_at` | TIMESTAMPTZ | NOT NULL, default `now()` |

**Indexes:** `email`, `created_at`

---

### tools

Registered computation programs with runtime configuration and schemas.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `slug` | VARCHAR(120) | NOT NULL, UNIQUE |
| `name` | VARCHAR(200) | NOT NULL |
| `description` | TEXT | |
| `runtime_type` | VARCHAR(20) | NOT NULL, CHECK `(python, cpp)` |
| `install_mode` | VARCHAR(20) | NOT NULL, CHECK `(submodule, pypi, binary)` |
| `source_reference` | TEXT | Path or URL for the tool source |
| `package_name` | VARCHAR(200) | PyPI package name (for `pypi` mode) |
| `executable_path` | TEXT | Binary path (for `binary` mode) |
| `entrypoint` | TEXT | Command to invoke the tool |
| `version` | VARCHAR(50) | Current version label |
| `default_command_template` | TEXT | Template with `${variable}` placeholders |
| `input_schema_json` | JSONB | JSON Schema for job inputs |
| `output_schema_json` | JSONB | Expected output format description |
| `artifact_rules_json` | JSONB | Glob patterns for artifact collection |
| `resource_defaults_json` | JSONB | Default timeout, memory limits |
| `is_active` | BOOLEAN | NOT NULL, default `TRUE` |
| `created_at` | TIMESTAMPTZ | NOT NULL |
| `updated_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `slug`, `created_at`

---

### tool_versions

Version history for tools, tracking changes in install manifests and command templates.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `tool_id` | UUID | FK → `tools(id)` ON DELETE CASCADE |
| `version_label` | VARCHAR(50) | NOT NULL |
| `install_manifest_json` | JSONB | |
| `command_template` | TEXT | |
| `compatibility_notes` | TEXT | |
| `created_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `tool_id`, `created_at`

---

### jobs

Job execution records with full lifecycle tracking.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `public_id` | VARCHAR(12) | NOT NULL, UNIQUE — user-facing short ID |
| `user_id` | UUID | FK → `users(id)` ON DELETE SET NULL |
| `tool_id` | UUID | FK → `tools(id)` ON DELETE RESTRICT |
| `tool_version_id` | UUID | FK → `tool_versions(id)` ON DELETE SET NULL |
| `status` | VARCHAR(20) | NOT NULL, CHECK `(pending, queued, running, succeeded, failed, cancelled, timed_out)`, default `pending` |
| `submit_source` | VARCHAR(50) | e.g. `web`, `api`, `cli` |
| `created_at` | TIMESTAMPTZ | NOT NULL |
| `queued_at` | TIMESTAMPTZ | Set when status → `queued` |
| `started_at` | TIMESTAMPTZ | Set when status → `running` |
| `finished_at` | TIMESTAMPTZ | Set on terminal status |
| `cancelled_at` | TIMESTAMPTZ | Set when status → `cancelled` |
| `timeout_seconds` | INT | Overrides tool default |
| `retry_count` | INT | NOT NULL, default `0` |
| `working_directory` | TEXT | Filesystem path to job workdir |
| `exit_code` | INT | Process exit code |
| `failure_reason` | TEXT | Human-readable error message |
| `scheduler_name` | VARCHAR(100) | Which scheduler dispatched this job |
| `runner_host` | VARCHAR(200) | Machine that ran the job |
| `seashells_session_url` | TEXT | Live terminal streaming URL |

**Indexes:** `public_id`, `user_id`, `tool_id`, `status`, `created_at`

---

### job_inputs

Input parameters submitted with a job.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs(id)` ON DELETE CASCADE |
| `input_json` | JSONB | Raw input as submitted by the user |
| `normalized_cli_args_json` | JSONB | Rendered CLI arguments |
| `uploaded_input_manifest_json` | JSONB | Uploaded file references |
| `created_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `job_id`

---

### job_events

Lifecycle events recorded during job execution.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs(id)` ON DELETE CASCADE |
| `level` | VARCHAR(10) | NOT NULL, CHECK `(debug, info, warn, error)` |
| `event_type` | VARCHAR(50) | e.g. `status_change`, `retry`, `timeout` |
| `message` | TEXT | |
| `payload_json` | JSONB | Additional structured data |
| `created_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `job_id`, `created_at`

---

### job_logs

Captured process output, stored in ordered chunks per stream.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs(id)` ON DELETE CASCADE |
| `stream_type` | VARCHAR(10) | NOT NULL, CHECK `(stdout, stderr, system)` |
| `chunk_index` | INT | NOT NULL — sequence number per `(job_id, stream_type)` |
| `content` | TEXT | Log content for this chunk |
| `created_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `job_id`, `created_at`

`chunk_index` is assigned per `(job_id, stream_type)` pair by `log_service.append_log()`, enabling incremental log retrieval.

---

### job_results

Summary data produced by a completed job.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs(id)` ON DELETE CASCADE, UNIQUE |
| `summary_json` | JSONB | High-level result summary |
| `metrics_json` | JSONB | Numeric metrics (runtime, memory) |
| `result_json` | JSONB | Full structured result |
| `completed_successfully` | BOOLEAN | |
| `created_at` | TIMESTAMPTZ | NOT NULL |
| `updated_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `job_id`

---

### artifacts

Output files collected from the job working directory after execution.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `job_id` | UUID | FK → `jobs(id)` ON DELETE CASCADE |
| `category` | VARCHAR(50) | Grouping label |
| `logical_name` | VARCHAR(200) | Original filename within workdir |
| `storage_backend` | VARCHAR(20) | NOT NULL, default `local` |
| `storage_key` | TEXT | Path in the storage backend |
| `file_name` | VARCHAR(500) | Display filename |
| `mime_type` | VARCHAR(100) | |
| `size_bytes` | BIGINT | |
| `sha256` | VARCHAR(64) | Integrity hash |
| `is_primary` | BOOLEAN | NOT NULL, default `FALSE` |
| `created_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `job_id`, `created_at`

---

### app_settings

Key-value configuration store for system-wide settings.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `key` | VARCHAR(100) | NOT NULL, UNIQUE |
| `value_json` | JSONB | |
| `updated_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `key`

---

### user_preferences

Per-user UI preferences.

| Column | Type | Constraints |
|---|---|---|
| `id` | UUID | PK |
| `user_id` | UUID | FK → `users(id)` ON DELETE CASCADE, UNIQUE |
| `theme` | VARCHAR(10) | NOT NULL, CHECK `(light, dark, system)`, default `system` |
| `accent_color` | VARCHAR(20) | NOT NULL, default `turquoise` |
| `particles_enabled` | BOOLEAN | NOT NULL, default `TRUE` |
| `created_at` | TIMESTAMPTZ | NOT NULL |
| `updated_at` | TIMESTAMPTZ | NOT NULL |

**Indexes:** `user_id`

---

## PostgreSQL extensions

The schema requires two extensions:

- **uuid-ossp** — UUID primary key generation via `uuid_generate_v4()`
- **pg_trgm** — Trigram indexing for future text search capabilities

---

## Design principles

- **Foreign keys with explicit ON DELETE** — cascades for child records, `RESTRICT` for critical references (tools cannot be deleted while jobs reference them), `SET NULL` for optional links.
- **CHECK constraints** — enum-like columns use `CHECK` constraints rather than PostgreSQL `ENUM` types for easier migration.
- **JSONB for extensibility only** — core relational data uses typed columns; JSONB is reserved for schemas, manifests, and open-ended payloads.
- **Timestamps on everything** — `created_at` on all tables, `updated_at` where records are mutable.
- **23 indexes** — covering foreign keys, unique lookups, and common filter/sort paths.
