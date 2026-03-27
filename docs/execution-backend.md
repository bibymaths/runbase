# Execution Backend

The execution backend is responsible for running tool processes, capturing output, enforcing resource limits, and collecting artifacts. It consists of three layers: **runners**, **schedulers**, and **workers**.

---

## Runners

Runners implement the `BaseRunner` template-method pattern defined in `app/runners/base.py`. Each runner knows how to prepare a working directory, render a command, execute a subprocess, and collect output files.

### Runner lifecycle

```mermaid
flowchart TD
    A[BaseRunner.run] --> B[Load job & tool from DB]
    B --> C["transition_status → running"]
    C --> D[prepare_workdir]
    D --> E[render_command]
    E --> F[Execute subprocess]
    F --> G[Stream logs via queue.Queue]
    G --> H{Exit code?}
    H -->|0| I[collect_artifacts]
    I --> J["transition_status → succeeded"]
    J --> K[record_result]
    H -->|non-zero| L["transition_status → failed"]
    H -->|timeout| M["transition_status → timed_out"]
    F --> N[Drain log queue after join]
```

### Template methods

Subclasses must implement these four methods:

| Method | Purpose |
|---|---|
| `prepare_workdir(job, tool)` | Create and validate the working directory |
| `render_command(tool, job_input)` | Build the command list with `${variable}` substitution |
| `collect_artifacts(job, workdir)` | Glob the workdir for output files matching artifact rules |
| `execute(job_id, db_url)` | Entry point called by the scheduler |

### Built-in runners

| Runner | Runtime | Install mode | How it works |
|---|---|---|---|
| `PythonSubmoduleRunner` | python | submodule | Checks out a git submodule, runs via `python -m` |
| `PythonPypiRunner` | python | pypi | Installs a PyPI package into a venv, runs the entrypoint |
| `CppSubmoduleRunner` | cpp | submodule | Checks out source, compiles with `make`/`cmake`, runs the binary |
| `CppBinaryRunner` | cpp | binary | Runs a pre-compiled binary directly |

### Runner registry

Runners are registered in `app/runners/registry.py` as a map from `(runtime_type, install_mode)` to runner class:

```python
_REGISTRY = {
    ("python", "submodule"): PythonSubmoduleRunner,
    ("python", "pypi"):      PythonPypiRunner,
    ("cpp", "submodule"):    CppSubmoduleRunner,
    ("cpp", "binary"):       CppBinaryRunner,
}
```

!!! note
    The registry is not currently consulted by the scheduler. `LocalScheduler` instantiates `LocalRunner` directly, which is a concrete `BaseRunner` subclass that executes any tool as a local subprocess. The registry and named runner classes (`PythonSubmoduleRunner`, `CppBinaryRunner`, etc.) exist as the intended extension point for future work where the scheduler will select a runner based on the tool's `runtime_type` and `install_mode`.

New runners can be registered dynamically for future use:

```python
from app.runners.registry import register_runner

register_runner("python", "conda", MyCondaRunner)
```

---

## Process isolation and security

### Environment sanitization

`BaseRunner._sanitize_env()` builds a minimal subprocess environment containing only safe variables:

- `PATH`
- `HOME`
- `LANG`, `LC_ALL`
- `TMPDIR`, `TMP`, `TEMP`

All other environment variables — including secrets, API keys, and database credentials — are stripped to prevent accidental leakage to tool processes.

### Resource limits

On Linux, `BaseRunner._make_preexec()` sets process resource limits before `exec`:

| Limit | Value | Purpose |
|---|---|---|
| `RLIMIT_CPU` | `timeout + 60s` | Hard CPU time limit with grace period |
| `RLIMIT_AS` | `4 GB` | Address space cap to prevent memory exhaustion |

These limits apply to the subprocess and all its children.

### Working directory isolation

Each job runs in its own temporary working directory. Tool processes cannot access files outside their workdir unless the tool explicitly provides paths.

---

## Log streaming

Subprocess stdout and stderr are captured via non-blocking reader threads that push chunks into a thread-safe `queue.Queue`:

```mermaid
flowchart LR
    subgraph Subprocess
        STDOUT[stdout pipe]
        STDERR[stderr pipe]
    end

    subgraph "Reader threads"
        R1[stdout reader]
        R2[stderr reader]
    end

    subgraph "Main thread"
        Q[queue.Queue]
        DB[(job_logs table)]
    end

    STDOUT --> R1
    STDERR --> R2
    R1 -->|push| Q
    R2 -->|push| Q
    Q -->|drain after join| DB
```

Each chunk is stored as a `job_logs` row with a `stream_type` (stdout/stderr/system) and an auto-incrementing `chunk_index` scoped to `(job_id, stream_type)`.

**Design constraint:** No SQLAlchemy `Session` is accessed from reader threads. All database writes happen in the main thread after joining the readers.

---

## Artifact collection

After a successful run, the runner calls `collect_artifacts()` which:

1. Reads `artifact_rules_json` from the tool — either a list of glob patterns or a dict with a `patterns` key.
2. If no rules are configured, collects **all files** in the working directory.
3. For each matched file, computes SHA-256, determines MIME type, and creates an `artifacts` row with the storage key.
4. Files are moved to the artifact storage root (local filesystem by default).

---

## Schedulers

Schedulers are the bridge between the API and runners. They decide when and where to execute jobs.

### Local scheduler

`app/schedulers/local_scheduler.py` — an in-process scheduler backed by `ThreadPoolExecutor`.

**Behavior:**

1. `poll()` scans for pending jobs (up to available thread-pool slots).
2. For each pending job, calls `enqueue(job_id)` which transitions the job to `queued` and submits it to the thread pool.
3. Auto-retry: failed/timed-out jobs that haven't exhausted their `max_retries` budget are automatically re-enqueued.
4. `_on_complete()` callback logs errors and cleans up finished futures.

**Configuration:**

| Setting | Default | Description |
|---|---|---|
| `RUNNER_TYPE` | `local` | Reserved for future scheduler selection; currently ignored — the worker always creates a `LocalScheduler`. |
| `BATCH_SIZE` | `10` | Max jobs to process when running in `--batch` mode; the continuous `poll()` always dispatches up to available thread-pool slots (`max_workers`). |
| `MAX_RETRIES` | `3` | Retry budget per job |

### SLURM adapter

`app/schedulers/slurm_adapter.py` — an adapter that generates SLURM `sbatch`, `squeue`, and `scancel` commands.

!!! warning
    The SLURM adapter is a development-mode stub. It logs the commands that would be executed but does not invoke SLURM binaries. Replace logging with actual subprocess calls for production HPC deployment.

**Stub methods:**

| Method | Generated command |
|---|---|
| `enqueue(job_id)` | `sbatch --partition=... --account=... --qos=...` |
| `poll()` | `squeue --format=...` |
| `cancel(job_id)` | `scancel <slurm_job_id>` |
| `heartbeat()` | Returns config metadata |

---

## Workers

Workers provide the execution loop that continuously polls the scheduler for pending jobs.

### Continuous mode

```bash
cd apps/api
python -m app.workers
```

Runs an infinite poll loop:

1. Calls `scheduler.poll()` every `--poll-interval` seconds (default: 2).
2. Handles `SIGINT` and `SIGTERM` for graceful shutdown.
3. Logs dispatched job counts.

### Batch mode

```bash
cd apps/api
python -m app.workers --batch --batch-size 50 --workers 8
```

Processes up to `batch_size` pending jobs, then exits. Useful for cron-triggered or CI-triggered execution.

### CLI options

| Flag | Default | Description |
|---|---|---|
| `--batch` | off | Run in batch mode (process N jobs, then exit) |
| `--batch-size` | `10` | Max jobs to process in batch mode |
| `--workers` | `4` | Thread pool size |
| `--poll-interval` | `2.0` | Seconds between poll cycles (continuous mode) |

---

## Job status state machine

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> queued : scheduler.enqueue()
    pending --> cancelled : cancel_job()
    queued --> running : runner starts
    queued --> cancelled : cancel_job()
    running --> succeeded : exit code 0
    running --> failed : non-zero exit
    running --> cancelled : cancel_job()
    running --> timed_out : timeout exceeded
```

**Timestamp mapping:**

| Transition | Timestamp field set |
|---|---|
| → `queued` | `queued_at` |
| → `running` | `started_at` |
| → `succeeded` / `failed` / `timed_out` | `finished_at` |
| → `cancelled` | `cancelled_at` |

**Idempotency:** Transitioning to the same status is a no-op — the service returns the job as-is with a diagnostic event.
