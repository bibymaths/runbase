# Database Migration Notes — AlgoCell

## Current state

Schema is defined in `packages/db/schema.sql` (PostgreSQL DDL) and mirrored by
SQLAlchemy 2.x models in `apps/api/app/models/`.

Alembic is fully configured under `apps/api/alembic/` with a baseline migration
(`0001_baseline`) that creates all tables from scratch.

## How to apply the schema

### Option A — via Docker init script

```bash
cd infra
docker compose up -d   # schema.sql is mounted as an init script
```

### Option B — via Alembic migrations (preferred for ongoing changes)

```bash
cd apps/api
alembic upgrade head
```

To generate a new migration after changing ORM models:

```bash
cd apps/api
alembic revision --autogenerate -m "describe your change"
alembic upgrade head
```

### Option C — raw SQL

```bash
psql -U algocell -d algocell -f packages/db/schema.sql
```

## Notes on extensions

- `uuid-ossp` is required for `uuid_generate_v4()` (PostgreSQL only; SQLite tests
  use Python-generated UUIDs).
- `pg_trgm` is available for future full-text / trigram search indexes.

## Design decisions

- UUIDs throughout for safe distributed ID generation.
- `jobs` use a 12-char `public_id` for URL-friendly references.
- SQLAlchemy models use `String(36)` for UUID columns and `JSON` (not `JSONB`)
  to stay SQLite-compatible in tests.
- All timestamps use `TIMESTAMPTZ` in PostgreSQL for timezone safety.
- CHECK constraints enforce valid enum values at the database level.
- Central enums live in `app/core/enums.py` and are shared across models,
  schemas, and services.

