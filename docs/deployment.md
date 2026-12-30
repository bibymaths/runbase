# Deployment

Runbase runs on a single machine with no Docker and no root: the default
database is a SQLite file, so Python, [uv](https://docs.astral.sh/uv/) and
Node.js are all it needs. PostgreSQL is fully supported through
`DATABASE_URL`, and Docker is optional.

---

## Local development

### Prerequisites

- Python 3.12+
- Node.js 20+ and npm
- [uv](https://docs.astral.sh/uv/) (recommended Python package manager)
- Optional: PostgreSQL (a server, or Docker to run one)

### 1. Choose a database

**SQLite (default).** Nothing to install or start. The API and the worker use
`sqlite:///./data/app.db`, a file under `apps/api/data/` that is created on
first use. Every connection turns on foreign keys and WAL journalling, so the
API and the worker can use the file at the same time.

**PostgreSQL (optional).** Install the driver and point `DATABASE_URL` at the
server:

```bash
cd apps/api
uv sync --extra dev --extra postgres
export DATABASE_URL=postgresql+psycopg://runbase_db:runbase_db@localhost:5432/runbase_db
```

With Docker, `infra/docker-compose.yml` starts a PostgreSQL 16 server with
that user, password and database (the rest of the stack is optional, see
[Docker Compose](#docker-compose)):

```bash
cd infra
docker compose up -d db
```

Name the driver in the URL: `postgresql+psycopg://` (psycopg 3, the
`postgres` extra). A bare `postgresql://` asks SQLAlchemy for the same driver.

### 2. Start the API

```bash
cd apps/api
uv sync --extra dev
uv run python -m app.db.migrate      # create or update the tables (the API also does this at start-up)
uv run uvicorn app.main:app --reload --port 8000
```

The API serves on [http://localhost:8000](http://localhost:8000) with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Start the frontend

```bash
npm ci        # from the repository root (npm workspaces)
npm run dev
```

The frontend runs on [http://localhost:3000](http://localhost:3000).

### 4. Start a worker (optional)

To process jobs, start the worker loop in a separate terminal:

```bash
cd apps/api
uv run python -m app.workers
```

Or process a batch of pending jobs and exit:

```bash
cd apps/api
uv run python -m app.workers --batch --batch-size 20
```

---

## Environment variables

Every setting comes from the environment or a `.env` file, and
`infra/.env.example` documents each one (a test checks that it lists them
all). Copy it to `infra/.env`, the one place for a deployment's settings: the
API reads `infra/.env` and then `apps/api/.env` (which wins), and the web app
reads `infra/.env` at build time. Real environment variables win over both.

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` refuses to start while a required setting is missing, and names it |
| `PROJECT_NAME` | `Runbase` | Name in the API docs and the web app |
| `CONTACT_EMAIL` | empty | Contact in the API docs |
| `ACCENT_COLOR` | `turquoise` | The web app's accent until a user picks one: `turquoise`, `violet`, `rose`, `amber`, `sky`, `emerald` |
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy URL: a SQLite file (relative to the working directory), or `postgresql+psycopg://user:password@host:5432/db` |
| `AUTO_MIGRATE` | `true` | Apply the Alembic migrations when the API starts |
| `ARTIFACT_STORAGE_ROOT` | `storage_data` | Folder for job working directories, uploads and artifacts |
| `DEFAULT_JOB_TIMEOUT` | `3600` | Timeout (s) of a job that names none |
| `MAX_JOB_TIMEOUT` | `86400` | The most a job may ask for (s); larger requests get 422 |
| `MAX_RETRIES` | `3` | How often a failed job may be retried |
| `WORKER_CONCURRENCY` | `4` | Jobs the worker runs at the same time (default of `--workers`) |
| `WORKER_POLL_INTERVAL` | `2.0` | Seconds between the worker's polls (default of `--poll-interval`) |
| `BATCH_SIZE` | `10` | Jobs per run of `python -m app.workers --batch` |
| `SEASHELLS_ENABLED` | `false` | Stream job output to a Seashells server |
| `SEASHELLS_URL` | `https://seashells.io` | Seashells server URL |
| `CORS_ORIGINS` | `http://localhost:3000` | Browser origins allowed to call the API, comma-separated; `*` and localhost are refused in production |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Where the browser reaches the API (web app, build time) |
| `AUTH_MODE` | `jwt` | `jwt`, `single-user` or `none` (see [Authentication](#authentication)) |
| `JWT_SECRET` | random per process | Signs the tokens; 32+ characters, required in production |
| `JWT_EXPIRE_MINUTES` | `480` | How long a login lasts |
| `ADMIN_USERNAME` | empty | `single-user`: the admin; `jwt`: the first admin, created at start-up |
| `ADMIN_PASSWORD` | empty | Their password (12+ characters) |
| `SCHEDULER` | `local` | Where the worker runs jobs: `local` or `slurm` |
| `SLURM_PARTITION`, `SLURM_ACCOUNT`, `SLURM_QOS`, `SLURM_TIME`, `SLURM_MEM`, `SLURM_CPUS_PER_TASK` | empty | Options for every SLURM job; empty ones are left to the cluster |
| `STORAGE_BACKEND` | `local` | Where artifacts are kept: `local` or `s3` |
| `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_BUCKET_NAME`, `S3_REGION`, `S3_PREFIX` | empty | `STORAGE_BACKEND=s3`; the bucket is required in production |
| `RETENTION_WORKDIR_DAYS`, `RETENTION_ARTIFACT_DAYS` | `0` | Days after a job finished until `python -m app.cleanup --apply` deletes its folder or artifacts; 0 keeps them |
| `AFTER_JOB_HOOKS` | empty | `module:function` hooks called after a job finishes ([Execution backend](execution-backend.md#after-job-hooks)) |
| `HOOK_TIMEOUT_SECONDS` | `300` | The time each hook may take |
| `RO_CRATE_LICENSE` | empty | The licence (a URL) of jobs' RO-Crates; empty says none was set |
| `MAX_SWEEP_SIZE` | `1000` | The most jobs one sweep may create |
| `ENV_FILE` | `infra/.env` and `apps/api/.env` | Which `.env` files the API reads, separated by `:`; empty for none |

### Production

With `ENVIRONMENT=production`, the API checks its settings at start-up and
refuses to start, naming each problem:

- `AUTH_MODE` is not `none`;
- `JWT_SECRET` has 32 or more characters (`jwt` and `single-user`);
- `single-user` has `ADMIN_USERNAME` and an `ADMIN_PASSWORD` of 12 or more
  characters;
- `CORS_ORIGINS` names the web app's public origin (not `*`, not localhost).

### Authentication

`AUTH_MODE` chooses who may use the API, with the same settings and
behaviour as studybase:

| Mode | Who | Roles |
|---|---|---|
| `jwt` (default) | users with passwords in the `users` table; `POST /auth/login` issues a JSON Web Token signed with `JWT_SECRET`, valid for `JWT_EXPIRE_MINUTES` | `user` or `admin`, read from the database on every request |
| `single-user` | one admin, `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `admin` |
| `none` | no login: requests from this machine only (loopback), as an admin | `admin`; refused in production |

How the API answers a request:

```mermaid
flowchart TD
    R[A request] --> P{"/health or /auth/login?"}
    P -->|yes| OK[Answered]
    P -->|no| M{AUTH_MODE}
    M -->|none| L{From this machine?}
    L -->|yes| ADM[As the local admin] --> ROLE
    L -->|no| F403[403]
    M -->|"jwt / single-user"| T{A Bearer token?}
    T -->|no| F401[401]
    T -->|expired| F401
    T -->|invalid| F403
    T -->|valid| U{"The user exists and is active?<br/>(jwt: role read from the database)"}
    U -->|no| F403
    U -->|yes| ROLE{The route's role?}
    ROLE -->|too low| F403
    ROLE -->|enough| OK2["Answered; a write adds an audit row"]
```

Passwords are hashed with scrypt from Python's standard library. In `jwt`
mode, the first admin is created at start-up from `ADMIN_USERNAME` (an
email) and `ADMIN_PASSWORD`; more users come from the web app's admin
routes, `POST /admin/users`, or the command line:

```bash
cd apps/api
uv run python scripts/create_user.py --email ada@example.org --role admin
```

Without `JWT_SECRET`, development uses a random secret per process, so
logins end when the API restarts. With studybase next to it, the same
`AUTH_MODE`, users (log in with the same name) and `JWT_SECRET` let one login
work for both APIs.

---

## Database migrations

The schema has one source: the Alembic migrations in `apps/api/alembic/versions/`.
The API applies them to `DATABASE_URL` when it starts (`AUTO_MIGRATE=true`, the
default); set `AUTO_MIGRATE=false` to apply them yourself:

```bash
cd apps/api

# Apply all migrations
uv run python -m app.db.migrate

# Generate a new migration from model changes
uv run alembic revision --autogenerate -m "add new column"

# Downgrade one step
uv run python -m app.db.migrate downgrade -1
```

`packages/db/schema.sql` is generated from the migrations for reading only
(`python apps/api/scripts/dump_schema.py`); CI checks that it is up to date.
See `packages/db/migrations-notes.md` for how to change the schema.

---

## Docker Compose

Docker is optional. `infra/docker-compose.yml` runs the whole stack in
containers:

| Service | What | Port |
|---|---|---|
| `db` | PostgreSQL 16 (`runbase_db`) | 5432 |
| `api` | the API (`apps/api/Dockerfile`); migrates the database when it starts | 8000 |
| `worker` | the same image, running `python -m app.workers` | – |
| `web` | the web app, built for production (`apps/web/Dockerfile`) | 3000 |

```bash
cp infra/.env.example infra/.env          # set ADMIN_USERNAME, ADMIN_PASSWORD, JWT_SECRET
cd infra
docker compose up --build -d              # http://localhost:3000
docker compose exec api python -m app.tools register --all /tools/examples
docker compose logs -f worker
```

- **Settings** come from `infra/.env`. Compose sets `DATABASE_URL` (the `db`
  service) and `ARTIFACT_STORAGE_ROOT` (`/data/storage`) itself.
- **Storage:** the API and the worker share the `storage` volume, which holds
  the jobs' working folders and local artifacts.
- **Tools:** `../tools` is mounted at `/tools`. A relative `source_reference`
  such as `tools/examples/python-env-script` resolves there. The mount is
  writable, because uv and pixi keep a project's environment in its folder.
  The image has `uv`; for pixi tools, extend the image.
- **The web app's public values** (`NEXT_PUBLIC_API_URL`, `PROJECT_NAME`,
  `ACCENT_COLOR`) are fixed when the image is built: rebuild after changing
  them.
- **Only PostgreSQL**, for development without Docker otherwise:
  `docker compose up -d db`.

The API and worker run as a non-root user. CI builds both images and checks
the Compose file on every push.

---

## Production considerations

### API deployment

- Run with Gunicorn + Uvicorn workers: `gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker`
- Set `ENVIRONMENT=production`: the API then refuses to start while a required setting is missing
- SQLite suits one machine with one API process and one worker; for several API processes or hosts, use PostgreSQL (e.g. a managed instance such as AWS RDS or Cloud SQL)
- Configure `CORS_ORIGINS` to match your frontend domain
- Mount a persistent volume for `ARTIFACT_STORAGE_ROOT`, or keep artifacts in S3 (`STORAGE_BACKEND=s3`)

### Artifact storage

Artifacts go through one storage interface (`app/storage/__init__.py`, the
same as studybase's): `put`, `open`, `url`, `delete`, `exists`, `size` and
`keys`. `STORAGE_BACKEND` chooses where they are kept:

- `local` (default): files under `ARTIFACT_STORAGE_ROOT/artifacts/`;
- `s3`: objects in `S3_BUCKET_NAME` under `S3_PREFIX`, on AWS or any
  S3-compatible service (`S3_ENDPOINT_URL`, e.g. MinIO). Install the extra:
  `uv sync --extra s3`. With studybase in the same bucket, give each its own
  prefix.

Jobs' working folders always stay on the local filesystem, because runners
need real files; a job's artifacts are copied into the storage when it
succeeds. Downloads (`GET /artifacts/{id}/download`, with a login) stream from
the storage, and deleting an artifact deletes its stored file too.

Where a job's files live:

```mermaid
flowchart LR
    subgraph Local["ARTIFACT_STORAGE_ROOT (always local)"]
        WD["workdirs/&lt;job id&gt;/<br/>the job's working folder"]
    end
    subgraph Storage["STORAGE_BACKEND: local or s3"]
        ART["artifacts/&lt;id&gt;/&lt;file&gt;"]
        MAN["manifests/... (hooks may add files)"]
    end
    WD -->|"on success: files matching the artifact rules"| ART
    ART -->|"GET /artifacts/{id}/download, with a login"| U[The user]
    WD -.->|"RETENTION_WORKDIR_DAYS"| X1[deleted by python -m app.cleanup --apply]
    ART -.->|"RETENTION_ARTIFACT_DAYS"| X2[deleted by python -m app.cleanup --apply]
```

### Retention

`RETENTION_WORKDIR_DAYS` and `RETENTION_ARTIFACT_DAYS` delete a finished job's
working folder and its artifacts that many days after it finished; `0`, the
default, keeps them for ever. Nothing is deleted on its own: run the cleanup,
for example daily from cron.

```bash
cd apps/api
uv run python -m app.cleanup            # shows what is due (a dry run)
uv run python -m app.cleanup --apply    # deletes it
```

Jobs that have not finished are never touched, only folders inside
`ARTIFACT_STORAGE_ROOT` are deleted, and each deletion is a
`retention.cleanup` event on the job.

### Worker deployment

- Run workers as separate processes or containers.
- For HPC: set `SCHEDULER=slurm` and the `SLURM_*` options your cluster needs, and run the worker on a login node ([Execution backend](execution-backend.md#slurm-scheduler)).
- For cloud: adapt the scheduler to use a message queue (SQS, Redis, etc.).

### Frontend deployment

- Build: `npm run build`
- Deploy the `.next` output to Vercel, a Node.js server, or a static export.
- Set `NEXT_PUBLIC_API_URL` to the production API URL at build time.

### The documentation site

`.github/workflows/docs.yml` builds the docs (`zensical build --strict`) on
every push to `main` and deploys them to GitHub Pages. Turn Pages on once, with
**GitHub Actions** as the source (Settings → Pages), or from the command line:

```bash
gh api -X POST repos/OWNER/REPO/pages -f build_type=workflow
```

### Security checklist

- [ ] Set strong database credentials
- [ ] Enable HTTPS on API and frontend
- [ ] Configure CORS origins for production domains only
- [ ] Set `JWT_SECRET` (32+ characters) and keep `AUTH_MODE` at `jwt` or `single-user`
- [ ] Set appropriate resource limits for job execution
- [ ] Review artifact storage permissions
- [ ] Use a secrets manager for environment variables
