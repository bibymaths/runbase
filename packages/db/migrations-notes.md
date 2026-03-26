# Database Migration Notes — AlgoCell

## Current state

Schema is defined in `schema.sql`. The ORM matches this schema via SQLAlchemy 2.x models in `apps/api/app/models/`.

## How to apply the schema

### Option A — via Docker init script

```bash
cd infra
docker compose up -d   # schema.sql is mounted as an init script
```

### Option B — via Alembic migrations

```bash
cd apps/api
alembic init alembic
# Edit alembic/env.py to import app.models and use settings.database_url
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
```

### Option C — raw SQL

```bash
psql -U algocell -d algocell -f packages/db/schema.sql
```

## Notes on extensions

- `uuid-ossp` is required for `uuid_generate_v4()`.
- `pg_trgm` is available for future full-text / trigram search indexes.

## Design decisions

- UUIDs throughout for safe distributed ID generation.
- `jobs` use a 12-char `public_id` for URL-friendly references.
- SQLAlchemy models use `String(36)` for UUID columns and `JSON` (not `JSONB`) to stay SQLite-compatible in tests.
- All timestamps use `TIMESTAMPTZ` in PostgreSQL for timezone safety.
- CHECK constraints enforce valid enum values at the database level.
