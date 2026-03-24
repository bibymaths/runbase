# Database Migration Notes

## Current state

Schema is defined in `schema.sql`. The ORM matches this schema via SQLAlchemy 2.x models in `apps/api/app/models/`.

## How to apply the schema

### Option A — via the seeder (creates tables automatically)

```bash
cd apps/api
python -m app.seed.seed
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
psql -U bioplatform -d bioplatform -f packages/db/schema.sql
```

## Notes on extensions

- `uuid-ossp` is required for `uuid_generate_v4()`.
- `pg_trgm` is used for the `gin_trgm_ops` index on `studies.name`. Enable with: `CREATE EXTENSION IF NOT EXISTS pg_trgm;`
- Timescale is **not** required. The schema is compatible with standard PostgreSQL.
- `ptm_measurements`, `expression_measurements` are natural candidates for Timescale hypertables if time-based partitioning is desired.

## Design decisions

- UUIDs throughout for safe distributed ID generation.
- `jobs`, `peptides`, `ptm_sites` etc. use VARCHAR(36) primary keys to accept UUID strings directly from application layer without casting overhead.
- `jsonb` is used only for `samples.metadata` and `provenance.detail` — truly open-ended extensibility slots.
- All timestamps use `TIMESTAMPTZ` for timezone safety.
