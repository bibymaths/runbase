# AlgoCell — Computation-Job Platform

A modular platform for submitting, tracking, and managing computation jobs backed by pluggable algorithm tools. AlgoCell provides a tool registry, job execution engine with pluggable runners and schedulers, artifact management, and a minimal web interface.

## Repository structure

```
apps/
  api/        FastAPI backend (Python 3.12)
  web/        Next.js frontend (TypeScript)

packages/
  db/         SQL schema and migration notes

tools/
  examples/   Example tool integrations (Python, C++)

infra/
  docker-compose.yml   PostgreSQL via Docker (optional)
  .env.example         Environment template

docs/                  MkDocs Material documentation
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
cd apps/web
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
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
| **Tool** | A registered computation program (Python or C++) with metadata, input/output schemas, and version history |
| **Job** | A single execution of a tool with tracked status, logs, events, and output artifacts |
| **Runner** | A backend that executes a tool (local process, PyPI package, git submodule, C++ binary) |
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

**Runners** execute tool processes in isolated working directories with sanitized environments and resource limits. Four built-in runners cover Python (submodule, PyPI) and C++ (submodule, binary) tools.

**Schedulers** dispatch jobs to runners. The local scheduler uses a thread pool; the SLURM adapter generates HPC batch commands.

**Workers** poll the scheduler in a continuous loop or process a fixed batch and exit.

## Documentation

Full documentation is built with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).

```bash
pip install mkdocs-material
mkdocs serve -a 127.0.0.1:8001
```

Then open <http://localhost:8001> to browse the docs. The docs server uses port 8001 to avoid conflicting with the API on port 8000.

| Section | What it covers |
|---|---|
| [Architecture](docs/architecture.md) | System overview, component layers, request flow |
| [Data Model](docs/data-model.md) | PostgreSQL schema, table relationships, indexes |
| [API Contract](docs/api-contract.md) | REST endpoints, request/response examples |
| [Execution Backend](docs/execution-backend.md) | Runners, schedulers, workers, process isolation |
| [Tool Integration](docs/tool-integration.md) | Registering tools, runner types, extending the platform |
| [Frontend](docs/frontend.md) | Next.js pages, components, data fetching |
| [Theming](docs/theming.md) | Dark mode, accent colors, particle background |
| [Deployment](docs/deployment.md) | Local setup, Docker, production configuration |
| [Testing](docs/testing.md) | Test infrastructure, fixtures, running tests |
| [Contributing](docs/contributing.md) | Code style, commit conventions, PR workflow |

## License

See [LICENSE](LICENSE) for details.
