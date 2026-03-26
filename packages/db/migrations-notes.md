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
- SQLAlchemy ORM models use `String(36)` for UUID columns and `JSON` (not
  `JSONB`) to remain compatible with the SQLite engine used in unit tests.
- In the canonical PostgreSQL DDL (`packages/db/schema.sql`), all timestamps
  use `TIMESTAMPTZ` for timezone safety; the Alembic migration resolves this
  to a generic `DateTime` on SQLite (used in tests), which is acceptable.
- JSON columns use `JSONB` in `schema.sql` and in the Alembic migration
  (with a `with_variant(sa.JSON(), "sqlite")` fallback so tests continue to
  work).  The ORM models keep `JSON` for SQLite compatibility; when running
  against PostgreSQL the column is JSONB via the migration.  In production
  PostgreSQL, JSONB provides binary storage, deduplication, indexing, and
  faster operator support compared to plain JSON — this benefit is fully
  realised at the database level regardless of the `JSON` ORM type used for
  Python-side mapping.
- `schema.sql` is the authoritative source of truth for the production schema.
  The Alembic migration (`0001_baseline`) is kept in sync with it.  Where the
  ORM types differ from the SQL DDL (e.g. `String` vs `TIMESTAMPTZ`) this is
  intentional to keep unit-test portability.
- CHECK constraints (enforcing valid enum values at the database level) are
  present in both `schema.sql` and the Alembic baseline migration, covering:
  `users.role`, `tools.runtime_type`, `tools.install_mode`, `jobs.status`,
  `job_events.level`, `job_logs.stream_type`, `user_preferences.theme`.
  Application-layer validation (via central enums in `app/core/enums.py`)
  provides an additional enforcement layer independent of the DB dialect.
- Central enums live in `app/core/enums.py` and are shared across models,
  schemas, and services.

