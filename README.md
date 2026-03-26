# AlgoCell — Computation-Job Platform

A modular platform for submitting, tracking, and managing scientific computation jobs backed by pluggable algorithm tools.

## Repository structure

```
apps/
  api/        — FastAPI backend (Python 3.12)
  web/        — Next.js frontend (TypeScript)

packages/
  db/         — SQL schema + migration notes
  ui/         — Shared UI component library (future)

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
