# Execution Backend

The execution backend is responsible for running tool processes, capturing output, enforcing resource limits, and collecting artifacts. It consists of three layers: **runners**, **schedulers**, and **workers**.

---

## Runners

Runners implement the `BaseRunner` template-method pattern defined in `app/runners/base.py`. Each runner knows how to prepare a working directory, render a command, execute a subprocess, and collect output files.

### Runner lifecycle

```mermaid
flowchart TD
    A["BaseRunner.run(job)"] --> B[Load the job and tool]
    B --> C["queued → running"]
    C --> D[prepare_workdir]
    D --> E["environment_info + render_command"]
    E -->|"the tool cannot be run"| X["→ failed, with the reason"]
    E --> F["Run the command: no shell, sanitised environment,<br/>resource limits, the job's timeout"]
    F --> G[Log chunks through a queue]
    G --> H{How did it end?}
    H -->|exit code 0| I[collect_artifacts → storage]
    I --> J["→ succeeded, result"]
    H -->|non-zero| L["→ failed, exit code"]
    H -->|timeout| M["→ timed_out"]
    J --> K[After-job hooks, once]
    L --> K
    M --> K
    X --> K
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
| `EnvScriptRunner` | python | env-script | Runs a script inside a pixi or uv project's environment |

### Runner registry

Runners are registered in `app/runners/registry.py` as a map from `(runtime_type, install_mode)` to runner class:

```python
_REGISTRY = {
    ("python", "submodule"): PythonSubmoduleRunner,
    ("python", "pypi"):      PythonPypiRunner,
    ("cpp", "submodule"):    CppSubmoduleRunner,
    ("cpp", "binary"):       CppBinaryRunner,
    ("python", "env-script"): EnvScriptRunner,
}
```

The worker picks each job's runner from the registry (`runner_for(tool)`),
for the local scheduler and for SLURM alike; a combination with no runner
registered runs with the plain `LocalRunner`. A runner can record what a job
ran in by returning it from `environment_info(tool)`: the job gets an
`env.resolved` event with it, and its result's summary an `environment`
entry.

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
| `RLIMIT_AS` | the tool's `memory_mb`, else `JOB_MEMORY_LIMIT_MB` (4096 MiB; 0 for none) | Address space cap to prevent memory exhaustion |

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
| `SCHEDULER` | `local` | `local` (this thread pool) or `slurm` (below) |
| `WORKER_CONCURRENCY` | `4` | Jobs run at the same time (`max_workers`) |
| `BATCH_SIZE` | `10` | Max jobs to process when running in `--batch` mode; the continuous `poll()` always dispatches up to available thread-pool slots (`max_workers`). |
| `MAX_RETRIES` | `3` | Retry budget per job |

### SLURM scheduler

`app/schedulers/slurm_adapter.py` runs jobs on a SLURM cluster. Set
`SCHEDULER=slurm` and start the worker on a machine that can submit jobs (a
login node): it needs `sbatch`, `squeue`, `sacct` and `scancel` on `PATH`, and
`ARTIFACT_STORAGE_ROOT` on a filesystem that the compute nodes share. The
compute nodes only run the tool's command; they need no database access.

Each poll of the worker:

1. **Submits** every pending job: it prepares the job's working folder
   (and the tool's set-up: a cargo or Maven build, an renv restore, a
   Julia instantiate, all on the worker and in the shared storage), records
   the job's environment, renders the command, writes `.slurm/job.sbatch`
   there, with the runner's variables (`R_LIBS`, `JULIA_DEPOT_PATH`)
   exported before the command, and runs `sbatch --parsable`. The SLURM job
   id is stored on the job (`scheduler_job_id`) and the job becomes
   `queued`. A set-up that fails fails the job with its reason, before
   `sbatch`. The compute nodes need the tool's runtime (R, Julia, Java, ...)
   at the same paths as the worker.
2. **Cancels** in SLURM (`scancel`) every job cancelled through the API since
   the last poll.
3. **Updates states:** `squeue` for jobs SLURM still lists, `sacct` for the
   ones that ended. A finished job gets `.slurm/stdout.txt` and `stderr.txt` as
   its logs, its exit code, a result and, on success, its artifacts (the
   tool's artifact rules; the `.slurm/` folder is never an artifact).

The batch script:

```bash
#!/bin/bash
#SBATCH --job-name=runbase-<public id>
#SBATCH --chdir=<working folder>
#SBATCH --output=<working folder>/.slurm/stdout.txt
#SBATCH --error=<working folder>/.slurm/stderr.txt
#SBATCH --time=<minutes>          # and each option below that is set
export TMPDIR=<working folder>/tmp
mkdir -p "$TMPDIR"
<the tool's command>
```

**Options.** `SLURM_PARTITION`, `SLURM_ACCOUNT`, `SLURM_QOS`, `SLURM_TIME`,
`SLURM_MEM` and `SLURM_CPUS_PER_TASK` apply to every job, and a tool's
`resource_defaults_json` overrides them (`partition`, `account`, `qos`,
`time`, `memory_mb`, `cpu`). The template sets none of them: each one left
empty is left out of the script, so the cluster's own defaults apply. Fill
in what your cluster needs. The time limit is the job's own timeout (in
minutes, rounded up) unless `SLURM_TIME` or the tool sets one.

**States.**

| SLURM state | Job status |
|---|---|
| `PENDING`, `CONFIGURING`, `REQUEUED`, `RESIZING` | `queued` |
| `RUNNING`, `COMPLETING`, `STAGE_OUT`, `SUSPENDED` | `running` |
| `COMPLETED` | `succeeded` |
| `FAILED`, `OUT_OF_MEMORY`, `NODE_FAIL`, `BOOT_FAIL`, `DEADLINE`, `PREEMPTED` | `failed` |
| `TIMEOUT` | `timed_out` |
| `CANCELLED` (also "CANCELLED by …") | `cancelled` |

A job that ended between two polls still passes through `running`, so its
start time is set. A state not in the table is logged and the job is left
alone.

One job through SLURM:

```mermaid
sequenceDiagram
    participant DB
    participant W as Worker (login node)
    participant S as SLURM
    participant N as Compute node

    W->>DB: a pending job
    W->>W: working folder, .slurm/job.sbatch
    W->>S: sbatch --parsable job.sbatch
    S-->>W: 1234
    W->>DB: scheduler_job_id = 1234, → queued
    S->>N: runs job.sbatch (in the shared working folder)
    loop every poll
        W->>S: squeue --jobs 1234
        S-->>W: PENDING / RUNNING (→ running)
    end
    N-->>S: exit code
    W->>S: sacct --jobs 1234 (no longer in squeue)
    S-->>W: COMPLETED|0:0
    W->>DB: logs from .slurm/, artifacts, → succeeded, result
    W->>W: after-job hooks
```

**When SLURM cannot be reached** (a command is missing, times out, or reports
that it cannot contact the controller), nothing changes: pending jobs stay
pending, with one `slurm.unreachable` event on each, and submitted jobs keep
their status; the next poll tries again. A submission SLURM refuses (an
invalid account, say) fails the job with SLURM's message.

`python -m app.workers --batch` always runs jobs locally.

The tests (`tests/test_slurm.py`) use fake `sbatch`, `squeue`, `sacct` and
`scancel` commands on `PATH`; the fake `sbatch` runs the script itself. No
cluster is needed.

---

## Dependencies between jobs

Before each poll, the scheduler (local or SLURM, and `--batch`) cancels the
pending jobs whose dependency failed, was cancelled or timed out, with the
jobs after them, and then takes only pending jobs whose dependencies have all
succeeded (`app/services/dependencies.py`). A runner copies each dependency's
artifacts from the storage into `<workdir>/inputs/<alias>/` before the
command runs, so a command reads them as `${workdir}/inputs/<alias>/<file>`.
See [Pipelines](api-reference.md#pipelines).

---

## After-job hooks

A hook does something with a finished job's outputs (register them
elsewhere, index them, notify someone) without changing the template. It is a
Python callable that takes one `HookContext` (`app/hooks/__init__.py`):

| Field | Holds |
|---|---|
| `event` | why it is called: the job's final status, `succeeded`, `failed` or `timed_out` |
| `job` | `id`, `public_id`, `status`, `exit_code`, `failure_reason`, `user_id`, timestamps, `scheduler`, `scheduler_job_id` |
| `tool` | `slug`, `name`, `version`, `runtime_type`, `install_mode` |
| `inputs` | the job's inputs |
| `artifacts` | the kept outputs: `id`, `file_name`, `storage_key`, `mime_type`, `size_bytes`, `sha256` |
| `workdir` | the job's working folder, while retention keeps it |
| `storage` | the configured storage: `ctx.storage.open(artifact["storage_key"])` |

```python
def notify(ctx):
    print(ctx.job["public_id"], ctx.event, [a["file_name"] for a in ctx.artifacts])

notify.events = ("succeeded", "failed")  # default: ("succeeded",)
```

**Registering hooks.** `AFTER_JOB_HOOKS` lists `module:function` paths,
comma-separated, importable by the worker. An installed package can add hooks
through the `platform.hooks` entry point group, without any setting:

```toml
[project.entry-points."platform.hooks"]
manifest = "manifest_hook:write_manifest"
```

**When they run.** In the worker, once per job, after it has finished, on the
local scheduler and on SLURM alike. Cancelled jobs call none.

**Isolation.** Each hook runs with a time limit (`HOOK_TIMEOUT_SECONDS`, 300
by default). Every outcome is an event on the job: `hook.ok`, `hook.failed`
(could not be loaded, or raised; with the error) or `hook.timeout`. A hook
never changes the job's status, and the next hook runs either way.

`tools/examples/after-job-hook/` is a worked example: it writes
`manifests/<public_id>.json`, the job and the SHA-256 of each output, to the
storage. A project made from the template could, for example, add a hook that
runs `pkt-models register` on a finished run's bundle; that hook lives in the
project, not here.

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

A retry (`POST /jobs/{id}/retry`, for `failed`, `cancelled` and `timed_out`
jobs) does not change the job: it makes a new `pending` job with the same
inputs, checked against the tool's current schema.

**Timestamp mapping:**

| Transition | Timestamp field set |
|---|---|
| → `queued` | `queued_at` |
| → `running` | `started_at` |
| → `succeeded` / `failed` / `timed_out` | `finished_at` |
| → `cancelled` | `cancelled_at` |

**Idempotency:** Transitioning to the same status is a no-op — the service returns the job as-is with a diagnostic event.
