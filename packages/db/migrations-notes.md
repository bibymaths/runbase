# Database schema and migrations

## One source: the Alembic migrations

The schema is defined by the Alembic migrations in
`apps/api/alembic/versions/`. The SQLAlchemy models in `apps/api/app/models/`
describe the same schema, and a test checks that they agree
(`apps/api/tests/test_migrations.py`, on SQLite and, in CI, PostgreSQL).

`packages/db/schema.sql` is **generated** from the migrations, for reading and
review only. Do not edit it, and do not build databases from it:

```bash
python apps/api/scripts/dump_schema.py          # regenerate after a migration
python apps/api/scripts/dump_schema.py --check  # what CI runs
```

## Building or updating a database

The API migrates `DATABASE_URL` to the latest revision when it starts
(`AUTO_MIGRATE=true`, the default). To do it by hand, for example before
starting the worker on a fresh database:

```bash
cd apps/api
uv run python -m app.db.migrate                 # upgrade to head
uv run python -m app.db.migrate downgrade -1    # any other alembic command
```

## Changing the schema

1. Change the models in `apps/api/app/models/`.
2. Write a migration: `uv run alembic revision --autogenerate -m "what changed"`,
   then read and fix what it generated (autogenerate misses CHECK constraints).
3. Regenerate `schema.sql` with `python apps/api/scripts/dump_schema.py`.
4. Run the tests: `test_upgrade_head_matches_models` fails if the models and
   the migrations disagree.

## Types on both backends

`apps/api/app/db/types.py` holds the column types that behave the same on
SQLite and PostgreSQL:

| Type | PostgreSQL | SQLite |
|---|---|---|
| `UTCDateTime` | `TIMESTAMP WITH TIME ZONE` | `DATETIME`, stored as UTC |
| `JSONB` | `JSONB` | `JSON` |

Timestamps are always read back as aware UTC datetimes, and the API sends
them as ISO 8601 with the zone. Ids are `VARCHAR(36)` UUID strings made in
Python, so neither backend needs an extension.

CHECK constraints enforce the enum values at the database level, matching
`app/core/enums.py`: `users.role`, `tools.runtime_type`, `tools.install_mode`,
`jobs.status`, `job_events.level`, `job_logs.stream_type`,
`user_preferences.theme`. A new enum value needs a migration that changes the
constraint.

## Databases built from the old schema.sql

Before this change, `infra/docker-compose.yml` loaded a hand-written
`schema.sql` into PostgreSQL. That schema used native `UUID` columns and the
`uuid-ossp` and `pg_trgm` extensions, and had no `alembic_version` table, so
it cannot be adopted with `alembic stamp`. Back up any data you need, drop the
database (or the Docker volume: `docker compose down -v`), and let the
migrations build it again.
