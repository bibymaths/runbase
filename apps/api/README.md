# Runbase API

FastAPI backend for the Runbase computation-job platform.

## Quick start

```bash
cd apps/api
uv venv
uv pip install -e ".[dev]"
cp ../../infra/.env.example ../../infra/.env   # optional: every value is a default
uvicorn app.main:app --reload --port 8000
```

API docs: <http://localhost:8000/docs>

## Commands

| Command | Description |
|---|---|
| `uvicorn app.main:app --reload` | Dev server |
| `pytest` | Run tests |
| `ruff check .` | Lint |
| `mypy app` | Type-check |

## Structure

```
app/
  api/routes/    — FastAPI route handlers
  auth/          — Authentication helpers
  core/          — Config, error handling
  db/            — SQLAlchemy engine & session
  models/        — ORM models
  runners/       — Job execution backends
  schedulers/    — Job queue dispatch
  schemas/       — Pydantic request/response schemas
  services/      — Business logic
  storage/       — File storage abstraction
tests/           — pytest test suite
```
