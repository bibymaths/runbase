# Conventions shared with studybase

Runbase (this repository, the **job runner**) and
[studybase](https://github.com/bibymaths/studybase) (the **data catalogue**)
are two separate templates on the same stack. A project can use either one,
or both side by side: for example a catalogue of studies next to a service
that runs analyses on them, each from its own template, sharing a database
server, an identity setup and a deployment style.

They keep the choices below the same, so that someone who knows one knows the
other. This page lists each choice and where this repository implements it;
studybase's `docs/conventions.md` lists the same choices on its side.

## The shared choices

| Topic | Convention | Here | Status |
|---|---|---|---|
| Init method | A plain script, `scripts/init_project.py --name … --slug …`: rewrites the template variables, refuses a dirty tree, `--dry-run`, reports every file, removes the template-only parts | `scripts/init_project.py`, `template.toml`, `scripts/tests/` | done |
| Configuration | Everything from the environment or `infra/.env`, documented in `infra/.env.example`; `apps/api/.env` may override | `apps/api/app/core/config.py`, `infra/.env.example` (a test checks it lists every setting) | done |
| Database | SQLite by default (no server, no Docker); PostgreSQL through `DATABASE_URL` | `apps/api/app/db/session.py` (`create_engine_for`) | done |
| Schema | Alembic migrations are the one source; `packages/db/schema.sql` is generated or removed | `apps/api/alembic/versions/`, `apps/api/scripts/dump_schema.py` (generated, checked by a test), `apps/api/tests/test_migrations.py` | done |
| Auth modes | `AUTH_MODE` = `none` (local requests only; refused in production), `single-user` (one admin from `ADMIN_USERNAME` / `ADMIN_PASSWORD`), `jwt` (users and passwords; the default) | `apps/api/app/auth/__init__.py` | done |
| Auth settings | `AUTH_MODE`, `JWT_SECRET` (32+ characters, required in production), `JWT_EXPIRE_MINUTES`, `ADMIN_USERNAME`, `ADMIN_PASSWORD` | `apps/api/app/core/config.py` | done |
| Responses | no token `401`, expired `401`, invalid or too low a role `403` | `apps/api/app/auth/__init__.py`, `apps/api/tests/test_auth.py` (a role matrix of every write) | done |
| Storage | One interface (`put`, `open`, `url`, `delete`, `exists`, `size`): local files by default, S3-compatible optional (`STORAGE_BACKEND`, `S3_*`) | `apps/api/app/storage/__init__.py` (tested on moto, in-process and over HTTP) | done |
| Production check | `ENVIRONMENT=production`: refuse to start, naming what is missing | `Settings.production_problems()` in `apps/api/app/core/config.py` | done |
| CI layout | One workflow, `.github/workflows/ci.yml`: API lint; API tests on SQLite and PostgreSQL, Python 3.12 and 3.14; web lint, type check and build; docs build (strict); a template-only job that generates a project and tests it | `.github/workflows/ci.yml` | done |
| Python | 3.12 or newer; `apps/api/pyproject.toml` with hatchling; a committed `uv.lock` | `apps/api/pyproject.toml`, `apps/api/uv.lock` | done |
| Lint | ruff, rules `E`, `F`, `I`, `UP`, line length 100; `ruff format` | `apps/api/pyproject.toml`, `ruff.toml` (for `scripts/`) | done |
| Node.js | 20 or newer (`engines`), CI on 22; a committed `package-lock.json` | `package.json` (npm workspaces: `apps/web`, `packages/ui`), the root `package-lock.json` | done |
| Docs | `docs/` with `index.md`, `architecture.md`, `api-reference.md`, `deployment.md`, `new-project.md`; agent rules in `AGENTS.md` | `docs/`, `zensical.toml`, `AGENTS.md` | done |

The repository around the code follows studybase too: the community files
(`CONTRIBUTING.md`, `SECURITY.md`, `SUPPORT.md`, `CODE_OF_CONDUCT.md`,
`DISCLAIMER.md`, `TERMS_OF_USE.md`), `.github/rulesets/`, Dependabot, the
issue forms and pull-request template, `CODEOWNERS`, the docs deployment
(`docs.yml`) and the release workflow (`release.yml`). Both web apps are on
Next.js 16 and React 19.

## Where the two differ on purpose

- **Roles.** Both have an admin. The job runner adds `user`, who submits jobs
  and cancels or retries their own; the catalogue has `viewer` and `curator`.
  A shared deployment maps the same people to both.
- **Domain.** The job runner holds tools, jobs, logs and artifacts, and runs
  jobs on local workers or SLURM; the catalogue holds studies, datasets and
  measurements, with data-type packs. Running analyses is this template's job.
- **Login name.** Users log in here with their email; the login request takes
  `username` (as in studybase) or `email`. With one login for both, use the
  email as the studybase username.
- **Database access.** This API, its worker and its runners are synchronous
  (SQLAlchemy with psycopg 3, `postgresql+psycopg://`); studybase is async
  (aiosqlite, asyncpg). The URLs differ in their driver, the databases do not.
- **Package layout.** The API is a package, `apps/api/app/`; studybase keeps
  top-level modules in `apps/api/`.
- **Audit log.** Here one row per write, with the action and the user
  (`audit_logs`, `app/services/audit_service.py`); studybase records one row
  per changed record.
- **CORS.** On by default here (`http://localhost:3000`), because this web app
  calls the API from the browser; studybase's calls it from its server.
- **Retention.** Only here: `RETENTION_WORKDIR_DAYS`, `RETENTION_ARTIFACT_DAYS`
  (off by default) and `python -m app.cleanup`.
- **Releases.** `release.yml` here also checks the tag against the project
  files' versions, and passes the notes to `gh release create` as a file.
- **Docs theme.** This site uses the built-in teal palette, with no logo of
  its own.

## Using both side by side

- **One database server**, a database for each (`DATABASE_URL`), or SQLite
  files for local work.
- **One identity setup**: the same `AUTH_MODE` and the same users; with
  `jwt`, the same `JWT_SECRET` lets one login work for both APIs.
- **One storage**: the same S3 bucket with a prefix each (`S3_PREFIX`).
- **One deployment style**: each template's `infra/docker-compose.yml`, or
  both without Docker.
