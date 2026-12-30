# Start a new project

From the template to a first finished job, with Docker or without. Commands
run from the repository root unless a step says otherwise.

## 1. Create the repository

On GitHub, open the template and choose **Use this template → Create a new
repository**. Clone your new repository.

## 2. Give it your name

```bash
python scripts/init_project.py --name "Acme Jobs" --slug acme-jobs \
    --author "Ada Lovelace" --email ada@acme.example --repository acme/acme-jobs
git diff            # review what changed
git commit -am "Initialise Acme Jobs from the template"
```

It replaces the template's names (project, Python package, npm scope,
database, repository, docs URL), the licence holder, the contact email and the
default accent colour (`--accent-color`), and removes the template-only files.
`--dry-run` shows the changes first; `--help` lists every option. It needs
only Python 3.11 or newer, and refuses to run with uncommitted changes.

The screenshots in `docs/assets/screenshots/` show the template's name; the
init script cannot rewrite images, so take your own once your project runs.

## 3. Configure

```bash
cp infra/.env.example infra/.env
```

Every value is a default, so an empty `infra/.env` works for development.
The API reads `infra/.env` (then `apps/api/.env`); the web app reads
`infra/.env`. The ones a new project usually sets:

| Setting | Why |
|---|---|
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | the first admin (an email and 12+ characters), created at start-up |
| `JWT_SECRET` | signs logins; without it they end when the API restarts |
| `PROJECT_NAME` | shown in the API docs and the web app |
| `DATABASE_URL` | PostgreSQL instead of the default SQLite file |
| `ARTIFACT_STORAGE_ROOT` | where job folders and artifacts are kept |
| `WORKER_CONCURRENCY` | how many jobs run at the same time |
| `CORS_ORIGINS` | the web app's address, once it is not `localhost:3000` |

[Deployment](deployment.md#environment-variables) lists them all.

## 4. Start it

Without Docker (Python 3.12+, [uv](https://docs.astral.sh/uv/), Node.js 20+):

```bash
cd apps/api
uv sync --extra dev               # add "--extra postgres" for PostgreSQL
uv run uvicorn app.main:app --reload --port 8000   # migrates the database
```

```bash
npm ci                            # in a second terminal, from the repository root
npm run dev                       # http://localhost:3000
```

The database is a SQLite file, `apps/api/data/app.db`, created on first start.
API docs: <http://localhost:8000/docs>.

Every request needs a login. Log in as the admin from step 3, in the web app
(**Log in**) or with curl:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login -H 'Content-Type: application/json' \
    -d '{"username": "ada@acme.example", "password": "your admin password"}' \
    | python3 -c 'import json, sys; print(json.load(sys.stdin)["access_token"])')
AUTH="Authorization: Bearer $TOKEN"
```

Add more users with `uv run python scripts/create_user.py --email … --role user`
(in `apps/api`) or `POST /admin/users`. A `user` submits jobs; an `admin` also
registers tools.

## 5. Register a first tool

A tool is a command template: `${name}` placeholders are filled from a job's
inputs and `${workdir}` is the job's working folder. The command runs in that
folder without a shell, so a tool writes its outputs as files there; the
artifact rules choose which files are kept.

```bash
cat > hello-tool.json <<'JSON'
{
  "slug": "hello",
  "name": "Hello",
  "runtime_type": "python",
  "install_mode": "pypi",
  "default_command_template": "python3 -c \"open('hello.txt', 'w').write('Hello, ${name}!')\"",
  "artifact_rules_json": {"patterns": ["*.txt"]}
}
JSON
curl -X POST http://localhost:8000/tools -H "$AUTH" -H 'Content-Type: application/json' \
    -d @hello-tool.json
```

Or register from the command line: `python -m app.tools register` takes
`tool.json` files (or folders holding one), creates or updates each tool, and
prints what changed; `--dry-run` only shows it. The template's five examples,
in one go:

```bash
cd apps/api
uv run python -m app.tools register --all ../../tools/examples
```

That is `POST /tools`; [Tool integration](tool-integration.md) covers the
runner types (Python package or submodule, C++ binary or submodule) and the
examples in `tools/examples/`.

## 6. Submit a job

```bash
curl -X POST http://localhost:8000/jobs -H "$AUTH" -H 'Content-Type: application/json' \
    -d '{"tool_slug": "hello", "input_json": {"name": "world"}}'
```

`POST /jobs` answers with the job, `"status": "pending"`, and its
`public_id`. A worker runs it:

```bash
cd apps/api
uv run python -m app.workers            # keeps polling; Ctrl-C stops it
# or: uv run python -m app.workers --batch   (run what is pending, then exit)
```

Then `GET /jobs/<public_id>` shows `succeeded`, `GET /jobs/<public_id>/logs`
its output and `GET /jobs/<public_id>/artifacts` the kept files, which
`GET /artifacts/<id>/download` returns. The web app shows the same under
**Jobs**.

From Python or the shell, the client in `apps/client` does the same
([Python client and CLI](client.md)):

```bash
pip install -e apps/client
runbase login --url http://localhost:8000 --username ada@acme.example
runbase submit hello -i name=world --follow
```

The dashboard then shows the job; its page, the output as it arrives:

![The dashboard: what is waiting and running, the success rate over 14 days, jobs per day by status and run times by tool](assets/screenshots/dashboard.png)

![A finished job's page: its times, exit code and runner, and its log, "epsilon: n=2 mean=6.000"](assets/screenshots/job.png)

## 7. Deploy

Set `ENVIRONMENT=production`, a `JWT_SECRET` of 32+ characters and
`CORS_ORIGINS` (the web app's public origin) in `infra/.env`; the API refuses to start in production while a required
setting is missing, and names it.

- **Without Docker:** run the API (`uvicorn` or `gunicorn` with Uvicorn
  workers), one worker (`python -m app.workers`) and the built web app
  (`npm run build && npm run start`) as services, on SQLite for one machine or
  on PostgreSQL.
- **With Docker:** `cd infra && docker compose up --build -d` runs
  PostgreSQL, the API, a worker and the web app; `docker compose up -d db`
  runs only PostgreSQL, for the processes above
  (`DATABASE_URL=postgresql+psycopg://runbase_db:runbase_db@localhost:5432/runbase_db`).

[Deployment](deployment.md) covers both, and the production checklist.
