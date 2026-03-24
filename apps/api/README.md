# BioPlat API

FastAPI backend for the bioinformatics platform template.

## Quick start

```bash
# Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create venv and install
cd apps/api
uv venv
uv pip install -e ".[dev]"

# Copy env and configure database
cp ../../infra/.env.example .env
# Edit .env to match your Postgres credentials

# Initialize database schema and seed demo data (after Postgres is up)
python -m app.seed.seed    # creates tables based on models and loads demo data
# (Schema is also defined in packages/db/schema.sql for reference)

# Start the server
uvicorn app.main:app --reload --port 8000
```

The API will be at <http://localhost:8000>.  
Interactive docs: <http://localhost:8000/docs>

## Commands

| Command | Description |
|---|---|
| `uvicorn app.main:app --reload` | Dev server |
| `python -m app.seed.seed` | Create tables + seed demo data |
| `pytest` | Run tests |
| `ruff check .` | Lint |
| `mypy app` | Type-check |

## Structure

```
app/
  api/routes/   — FastAPI route handlers
  core/         — Config (pydantic-settings)
  db/           — SQLAlchemy engine & session
  models/       — ORM models (core, ptm, rnaseq, jobs)
  schemas/      — Pydantic request/response schemas
  services/     — Business logic (TBD)
  storage/      — File storage abstraction
  seed/         — Demo data seeder
tests/          — pytest test suite
```
