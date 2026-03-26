# AlgoCell — Computation-Job Platform

A modular platform for submitting, tracking, and managing computation jobs backed by pluggable algorithm tools. AlgoCell provides a tool registry, job execution engine with pluggable runners and schedulers, artifact management, and a minimal web interface.

## Repository structure

```
apps/
  api/        — FastAPI backend (Python 3.12)
  web/        — Next.js frontend (TypeScript)

packages/
  db/         — SQL schema + migration notes
  ui/         — Shared UI component library (future)

tools/
  examples/   — Example tool integrations (Python, C++)

infra/
  docker-compose.yml   — PostgreSQL via Docker
  .env.example         — Environment template
```

## Quick start

### 1. Start PostgreSQL

```bash
cd infra
docker compose up -d
```

### 2. Start the API

```bash
cd apps/api
uv venv && uv pip install -e ".[dev]"
cp ../../infra/.env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

### 3. Start the frontend

```bash
cd apps/web
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
npm run dev
```

Frontend: <http://localhost:3000>

## Core concepts

| Concept | Description |
|---|---|
| **Tool** | A registered computation program (Python or C++) with metadata, input/output schemas, and version history |
| **Job** | A single execution of a tool with tracked status, logs, events, and output artifacts |
| **Runner** | A backend that executes a tool (local process, PyPI package, git submodule, C++ binary) |
| **Scheduler** | Dispatches jobs to runners (local in-process queue or SLURM adapter) |
| **Artifact** | An output file produced by a job, stored with metadata and downloadable via the API |
