# Runbase

**A modular computation-job platform for scientific algorithms.**

![The landing page: "Run your tools as tracked jobs", with one job drawn as a step trace from submitted to succeeded](assets/screenshots/landing.png)

Runbase lets you register external tools (Python, C++, Rust, Java, R or Julia programs, or container images), submit jobs against them through a REST API, and track execution — logs, events, artifacts — from a clean web interface.

---

## What Runbase provides

| Capability | Summary |
|---|---|
| **Tool registry** | Register programs in any language, or container images, with input schemas, versioning, and artifact rules |
| **Job lifecycle** | Submit → queue → run → succeed/fail with full status tracking |
| **Pluggable runners** | Execute tools as local processes, PyPI packages, git submodules, or pre-compiled binaries |
| **Schedulers** | Local thread-pool scheduler; SLURM adapter for HPC clusters |
| **Artifact management** | Collect, store, and download output files with metadata and integrity hashes |
| **Live log streaming** | Server-Sent Events endpoint for real-time stdout/stderr |
| **Web interface** | Next.js dashboard for browsing tools, monitoring jobs, and downloading results |

---

## Quick start

No Docker needed: the default database is a SQLite file
(`apps/api/data/app.db`). See [deployment](deployment.md) for PostgreSQL.

### 1. Start the API

```bash
cd apps/api
uv sync --extra dev
uv run python -m app.db.migrate   # the API also migrates at start-up
uv run uvicorn app.main:app --reload --port 8000
```

API docs: [http://localhost:8000/docs](http://localhost:8000/docs)

### 2. Start the frontend

```bash
npm ci        # from the repository root (npm workspaces)
npm run dev
```

Frontend: [http://localhost:3000](http://localhost:3000)

---

## Repository layout

```text
apps/
  api/          FastAPI backend (Python 3.12)
  web/          Next.js frontend (TypeScript)

packages/
  db/           SQL schema and migration notes

tools/
  examples/     Example tool integrations (Python, C++, Rust, Java, R, Julia, containers)

infra/
  docker-compose.yml    PostgreSQL via Docker (optional)
  .env.example          Environment template

docs/                   This documentation (Zensical)
```

---

## Core concepts

**Tool**
:   A registered computation program, in any language or container image, with metadata, input/output schemas, and version history.

**Job**
:   A single execution of a tool. Tracks status, logs, lifecycle events, and output artifacts.

**Runner**
:   A backend that prepares and executes a tool: a Python package or environment, a C++ or Rust build, any program, a jar, an R or Julia project, or a container image. See [Tool integration](tool-integration.md).

**Scheduler**
:   Dispatches jobs to runners. Ships with a local thread-pool scheduler and a SLURM scheduler (`sbatch`, `squeue`, `sacct`, `scancel`).

**Artifact**
:   An output file produced by a job, stored with metadata (MIME type, size, SHA-256) and downloadable via the API.

---

## Documentation sections

| Section | What it covers |
|---|---|
| [Start a new project](new-project.md) | From the template to a running job, with Docker or without |
| [Architecture](architecture.md) | System overview, component diagram, request flow |
| [Data Model](data-model.md) | PostgreSQL schema, table relationships, indexes |
| [API reference](api-reference.md) | REST endpoints, request/response examples |
| [Execution Backend](execution-backend.md) | Runners, schedulers, workers, process isolation |
| [Tool Integration](tool-integration.md) | Registering tools, runner selection matrix, tool.json format |
| [Frontend](frontend.md) | Next.js pages, components, data fetching |
| [Theming](theming.md) | Dark mode, accent colors, particles background |
| [Deployment](deployment.md) | Local setup, Docker, production configuration |
| [Testing](testing.md) | Test infrastructure, fixtures, running tests |
| [Contributing](contributing.md) | Code style, commit conventions, PR workflow |
