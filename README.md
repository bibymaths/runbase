# BioPlat — Bioinformatics Platform Template

A modular scientific data platform for PTM time-series studies, RNA-seq analysis, and sequence alignment jobs.

## Repository structure

```
apps/
  api/        — FastAPI backend (Python 3.12)
  web/        — Next.js 15.2.9 frontend (TypeScript)

packages/
  db/         — SQL schema + migration notes
  ui/         — Shared UI component library (future)

infra/
  docker-compose.yml   — PostgreSQL via Docker
  .env.example         — Environment template

docs/
  architecture.md
  data-model.md
  api-contract.md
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
python -m app.seed.seed        # creates tables + seeds demo data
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

## Supported modalities

| Modality | Status |
|---|---|
| PTM / mass spectrometry | ✓ schema + seed data |
| RNA-seq | ✓ schema + seed data |
| Sequence alignment jobs | ✓ schema + seed data + UI |
| General sequencing | skeleton (extend `features` + `measurements`) |

## Documentation

- [Architecture](docs/architecture.md)
- [Data model](docs/data-model.md)
- [API contract](docs/api-contract.md)
- [API README](apps/api/README.md)
- [Web README](apps/web/README.md)
