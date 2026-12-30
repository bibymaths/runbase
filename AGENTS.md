# Instructions for coding agents

Runbase is a job-runner template: a FastAPI API (`apps/api`, synchronous
SQLAlchemy) with a tool registry, jobs, logs and artifacts; a worker
(`python -m app.workers`) that runs jobs through runners (`app/runners/`) and
schedulers (`app/schedulers/`, local or SLURM); and a Next.js web app
(`apps/web`, with `packages/ui` in an npm workspace). SQLite by default,
PostgreSQL optionally. Read `docs/architecture.md`,
`docs/execution-backend.md` and `docs/deployment.md` first.

## Rules

- **Tests first.** Write the failing test, then the change. Run the whole
  suite before pushing:
  `cd apps/api && uv run pytest -q && uv run ruff check . && uv run ruff format --check .`,
  and from the root `npm run lint && npm run typecheck && npm run build`.
  The init script has its own tests: `pytest -q scripts/tests` from the root.
- **No Docker needed.** Every test runs on SQLite with no environment
  variables (`tests/conftest.py` reads no `.env` file). PostgreSQL runs in CI
  (`TEST_DATABASE_URL`, `MIGRATION_TEST_DATABASE_URL`).
- **One schema source.** Change the models (`app/models/`), add an Alembic
  migration (`uv run alembic revision --autogenerate -m "..."`, then read and
  fix it), and regenerate `packages/db/schema.sql`
  (`python apps/api/scripts/dump_schema.py`). Tests fail when the models, the
  migrations and `schema.sql` disagree. Use the column types in
  `app/db/types.py` (`UTCDateTime`, `JSONB`), so both backends behave alike.
- **Every write is protected and audited.** A new write endpoint needs a role
  (`Depends(require_user)` or `Depends(require_admin)` from `app.api.deps`)
  and records an audit row with the user (`audit_service.record(db, user,
  "thing.action", ...)`); add it to `WRITES`, the role matrix in
  `tests/test_auth.py`.
- **Jobs run without a shell.** A tool's command template is split with
  `shlex` before the inputs fill it in (a value is always one argument), and
  run in the job's working folder with a sanitised environment,
  resource limits and a timeout. Do not add `shell=True`; a tool writes its
  outputs as files.
- **Nothing project-specific in the template.** Runners, schedulers and hooks
  stay generic; a project's own tools and hooks live in the project made from
  the template. Never put the project name in code identifiers: it is a
  template variable.
- **Configuration through settings.** New settings go in
  `app/core/config.py` and `infra/.env.example`, with a comment (a test
  checks the example lists them all). Production requirements go in
  `Settings.production_problems()`.
- **No new dependency without a reason** stated in the pull request; pin it
  and commit the lock files (`apps/api/uv.lock` and the root `package-lock.json`).
- **Commits:** Conventional Commits, one per issue where possible, with
  `Closes #N` in the pull request.
- **Never** push to `main`, merge, tag, release or change repository
  settings; the owner does that.
