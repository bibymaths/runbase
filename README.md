<img src="apps/web/public/logo.svg" width="56" height="56" alt="">

# Runbase — Computation-Job Platform

A modular platform for submitting, tracking, and managing computation jobs backed by pluggable algorithm tools. Runbase provides a tool registry, job execution engine with pluggable runners and schedulers, artifact management, and a minimal web interface.

## Use this template

1. **Use this template → Create a new repository**, then clone it.
2. Give it your name. The script rewrites the template's names, licence
   holder, contact email and default accent, and removes the template-only
   files:

   ```bash
   python scripts/init_project.py --name "Acme Jobs" --slug acme-jobs \
     --author "Ada Lovelace" --email ada@acme.example --repository acme/acme-jobs
   git diff && git commit -am "Initialise from the template"
   ```

   `--dry-run` shows what would change first. The script needs only Python
   3.11+, and refuses to run with uncommitted changes.
3. Follow the quick start below.

## Repository structure

```
apps/
  api/        FastAPI backend (Python 3.12)
  web/        Next.js frontend (TypeScript)

packages/
  db/         SQL schema and migration notes

tools/
  examples/   Example tool integrations (Python, C++, Rust, Java, R, Julia, containers)

infra/
  docker-compose.yml   PostgreSQL via Docker (optional)
  .env.example         Environment template

docs/                  Documentation (Zensical)
```

## Quick start

No Docker needed: the default database is a SQLite file
(`apps/api/data/app.db`). See [deployment](docs/deployment.md) for PostgreSQL.

### 1. Start the API

```bash
cd apps/api
uv sync --extra dev
uv run python -m app.db.migrate   # the API also migrates at start-up
uv run uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### 2. Start the frontend

```bash
npm ci        # from the repository root (npm workspaces)
npm run dev
```

Frontend: <http://localhost:3000>

### 3. Start a worker (optional)

```bash
cd apps/api
python -m app.workers
```

## Core concepts

| Concept | Description |
|---|---|
| **Tool** | A registered computation program, in any language or container image, with metadata, input/output schemas, and version history |
| **Job** | A single execution of a tool with tracked status, logs, events, and output artifacts |
| **Runner** | A backend that executes a tool: a Python package or environment, a C++ or Rust build, any program, a jar, an R or Julia project, a container image |
| **Scheduler** | Dispatches jobs to runners (local in-process queue or SLURM adapter) |
| **Artifact** | An output file produced by a job, stored with metadata and downloadable via the API |

## Architecture

```
┌───────────┐     HTTP / SSE     ┌───────────────────────────────┐
│  Next.js  │ ◄────────────────► │         FastAPI API           │
│  Frontend │                    │  Routes → Services → Repos    │
└───────────┘                    │  Runners ← Scheduler ← Worker │
                                 └──────────────┬────────────────┘
                                                │
                              ┌─────────────────┼─────────────────┐
                              │                 │                 │
                         PostgreSQL       Local storage     Tool processes
```

**Runners** execute tool processes in isolated working directories with sanitized environments and resource limits. Built-in runners cover Python (PyPI, submodule, pixi or uv environments), C++ (built or prebuilt), Rust (cargo), Java and other JVM languages (a jar, or Maven or Gradle), R (renv), Julia (a project and its manifest), any program (`executable`), and Apptainer, Podman or Docker images. Each job records what pinned its software: a lock file's hash, a jar's or binary's, an image's digest.

**Schedulers** dispatch jobs to runners. The local scheduler uses a thread pool; the SLURM scheduler submits jobs to a cluster with `sbatch` and polls `squeue` and `sacct`.

**Workers** poll the scheduler in a continuous loop or process a fixed batch and exit.

## Documentation

The documentation site is built with [Zensical](https://zensical.org/) from
`docs/` (configuration: `zensical.toml`):

```bash
pip install -r requirements-docs.txt
zensical serve -a 127.0.0.1:8001
```

Then open <http://localhost:8001>. Port 8001 keeps it clear of the API on 8000.

| Section | What it covers |
|---|---|
| [Architecture](docs/architecture.md) | System overview, component layers, request flow |
| [Data Model](docs/data-model.md) | PostgreSQL schema, table relationships, indexes |
| [Start a new project](docs/new-project.md) | from the template to a running job |
| [API reference](docs/api-reference.md) | REST endpoints, request/response examples |
| [Execution Backend](docs/execution-backend.md) | Runners, schedulers, workers, process isolation |
| [Tool Integration](docs/tool-integration.md) | Registering tools, runner types, extending the platform |
| [Frontend](docs/frontend.md) | Next.js pages, components, data fetching |
| [Theming](docs/theming.md) | Dark mode, accent colors, particle background |
| [Deployment](docs/deployment.md) | Local setup, Docker, production configuration |
| [Testing](docs/testing.md) | Test infrastructure, fixtures, running tests |
| [Contributing](docs/contributing.md) | Code style, commit conventions, PR workflow |

## Sibling template

[studybase](https://github.com/bibymaths/studybase) is the data-catalogue
template on the same stack (FastAPI, Next.js, SQLite or PostgreSQL). The two
share their conventions, so a project can use both side by side.

## License

MIT: see [LICENSE](LICENSE).
