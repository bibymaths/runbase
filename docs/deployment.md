# Deployment

AlgoCell runs on a single machine with no Docker and no root: the default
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
export DATABASE_URL=postgresql+psycopg://algocell:algocell@localhost:5432/algocell
```

With Docker, `infra/docker-compose.yml` starts a PostgreSQL 16 server with
that user, password and database:

```bash
cd infra
docker compose up -d
```

Name the driver in the URL: `postgresql+psycopg://` (psycopg 3, the
`postgres` extra). A bare `postgresql://` asks SQLAlchemy for the same driver.

### 2. Start the API

```bash
cd apps/api
uv sync --extra dev
uv run alembic upgrade head          # create or update the tables
uv run uvicorn app.main:app --reload --port 8000
```

The API serves on [http://localhost:8000](http://localhost:8000) with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

### 3. Start the frontend

```bash
cd apps/web
npm install
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local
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

All configuration is managed through environment variables. Copy `infra/.env.example` to `apps/api/.env` and adjust values as needed.

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/app.db` | SQLAlchemy URL: a SQLite file (relative to the working directory), or `postgresql+psycopg://user:password@host:5432/db` |
| `APP_NAME` | `AlgoCell API` | Application name |
| `DEBUG` | `false` | Enable debug mode |
| `ARTIFACT_STORAGE_ROOT` | `storage_data` | Local directory for artifact files |
| `MAX_JOB_TIMEOUT` | `86400` | Maximum allowed job timeout (seconds) |
| `DEFAULT_JOB_TIMEOUT` | `3600` | Default job timeout (seconds) |
| `RUNNER_TYPE` | `local` | Reserved for future scheduler backends; currently only the local worker is supported and this setting is not read at runtime. |
| `MAX_RETRIES` | `3` | Maximum retry attempts per job |
| `BATCH_SIZE` | `10` | Default batch size used when running workers in `--batch` mode (for example `python -m app.workers --batch`); not used by the continuous worker loop. |
| `SEASHELLS_ENABLED` | `false` | Enable Seashells live terminal streaming |
| `SEASHELLS_URL` | `https://seashells.io` | Seashells server URL |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins (JSON array) |

Frontend configuration:

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend API base URL |

---

## Database migrations

AlgoCell uses Alembic for schema migrations. The migration environment is configured in `apps/api/alembic/`.

```bash
cd apps/api

# Apply all migrations
alembic upgrade head

# Generate a new migration from model changes
alembic revision --autogenerate -m "add new column"

# Downgrade one step
alembic downgrade -1
```

The initial schema is also available as raw SQL in `packages/db/schema.sql` for Docker-based initialization.

---

## Docker Compose

The `infra/docker-compose.yml` file provides PostgreSQL:

```yaml
services:
  postgres:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: algocell
      POSTGRES_PASSWORD: algocell
      POSTGRES_DB: algocell
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ../packages/db/schema.sql:/docker-entrypoint-initdb.d/01_schema.sql

volumes:
  postgres_data:
```

The schema file is mounted into `/docker-entrypoint-initdb.d/` so PostgreSQL executes it on first start.

---

## Production considerations

### API deployment

- Run with Gunicorn + Uvicorn workers: `gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker`
- Set `DEBUG=false`
- SQLite suits one machine with one API process and one worker; for several API processes or hosts, use PostgreSQL (e.g. a managed instance such as AWS RDS or Cloud SQL)
- Configure `CORS_ORIGINS` to match your frontend domain
- Mount a persistent volume for `ARTIFACT_STORAGE_ROOT`, or switch to S3/MinIO

### Artifact storage

In development, artifacts are stored on the local filesystem under `storage_data/`. The `LocalStorageBackend` class in `app/storage/local.py` provides:

```python
save(data, filename, sub="uploads")  # Store file, return relative path
get_path(storage_path)               # Resolve to absolute path
delete(storage_path)                 # Remove file
url(storage_path)                    # Return /files/{path} URL
```

For production, replace with an S3-compatible backend using the same interface. The `StorageBackend` enum already includes an `s3` value.

### Worker deployment

- Run workers as separate processes or containers.
- For HPC: configure `RUNNER_TYPE=slurm` and implement the SLURM adapter with real `sbatch` calls.
- For cloud: adapt the scheduler to use a message queue (SQS, Redis, etc.).

### Frontend deployment

- Build: `npm run build`
- Deploy the `.next` output to Vercel, a Node.js server, or a static export.
- Set `NEXT_PUBLIC_API_URL` to the production API URL at build time.

### Security checklist

- [ ] Set strong database credentials
- [ ] Enable HTTPS on API and frontend
- [ ] Configure CORS origins for production domains only
- [ ] Implement authentication enforcement (currently stub)
- [ ] Set appropriate resource limits for job execution
- [ ] Review artifact storage permissions
- [ ] Use a secrets manager for environment variables
