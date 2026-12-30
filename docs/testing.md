# Testing

Runbase uses pytest for backend tests with an in-memory SQLite database for fast, isolated test execution.

---

## Running tests

### Backend

```bash
cd apps/api
uv sync --extra dev
uv run pytest -q
```

No environment variables, no server and no Docker: the suite runs on
in-memory SQLite, with foreign keys on as in the app. It covers the API
routes, services, runners, schedulers, repositories, the migrations (they
must match the models) and a worker that runs a real job on a SQLite file.

To run the same suite on PostgreSQL, as CI does, point it at two empty
databases:

```bash
uv sync --extra dev --extra postgres
TEST_DATABASE_URL=postgresql+psycopg://user:pw@localhost:5432/apptest \
MIGRATION_TEST_DATABASE_URL=postgresql+psycopg://user:pw@localhost:5432/migtest \
uv run pytest -q
```

Lint and formatting:

```bash
uv run ruff check .
uv run ruff format --check .
```

### Frontend

```bash
npm ci               # from the repository root (npm workspaces)
npm run lint         # ESLint
npm run typecheck    # TypeScript type checking
npm run build        # production build
```

### Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

| Job | What it runs |
|---|---|
| API – ruff | `ruff check` and `ruff format --check` |
| API – py3.12/3.14 on sqlite/postgres | the test suite, four combinations; PostgreSQL 16 as a service container |
| API – storage on an S3 endpoint | `tests/test_storage.py` against moto's S3 server over HTTP |
| Web | `npm ci`, lint, type check, build (Node.js 22) |
| Docs | `zensical build --strict` |
| Shell scripts | `shellcheck` on the example tools' install scripts |

---

## Test infrastructure

### Database fixtures (`tests/conftest.py`)

Tests use SQLite in memory with a static connection pool, avoiding the need for a running PostgreSQL instance, and the app's own engine set-up (`create_engine_for`), so foreign keys are enforced. `TEST_DATABASE_URL` replaces it with another database.

```python
from app.db.session import create_engine_for

engine = create_engine_for("sqlite://", poolclass=StaticPool)
```

Key fixtures:

| Fixture | Scope | Purpose |
|---|---|---|
| `_create_tables` | session | Create all SQLAlchemy tables once per test session |
| `db` | function | Fresh database session per test, rolled back after |
| `client` | session | `TestClient(app)` with dependency overrides |

The `get_db` dependency is overridden to yield the test session:

```python
app.dependency_overrides[get_db] = lambda: db_session
```

### SQLite compatibility

SQLAlchemy models use `String(36)` for UUID columns instead of PostgreSQL-native `UUID`, ensuring compatibility with SQLite in tests. The column type resolves to the appropriate backend type at runtime.

---

## Test patterns

### Route tests

Route tests use the `TestClient` to make HTTP requests and assert on response status codes and JSON bodies:

```python
def test_list_tools(client):
    response = client.get("/tools")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "meta" in data
```

### Service tests

Service tests call service functions directly with a test database session:

```python
def test_submit_job(db):
    tool = create_test_tool(db)
    job = submit_job(db, tool_slug=tool.slug, input_json={"key": "value"})
    assert job.status == "pending"
    assert job.tool_id == tool.id
```

### Error assertion

Tests verify that domain errors raise the correct exception type:

```python
def test_cancel_succeeded_job_raises_conflict(db):
    job = create_succeeded_job(db)
    with pytest.raises(ConflictError):
        cancel_job(db, job.public_id)
```

---

## Linting

### Python (Ruff)

```bash
cd apps/api
ruff check .
```

Ruff is configured in `pyproject.toml`:

```toml
[tool.ruff]
target-version = "py312"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]
```

Rules:

| Code | Category |
|---|---|
| `E` | pycodestyle errors |
| `F` | pyflakes |
| `I` | isort (import sorting) |
| `UP` | pyupgrade (modern Python syntax) |

### Type checking (mypy)

```bash
cd apps/api
mypy app/
```

mypy 1.10.0 is included in dev dependencies but not yet enforced in CI.

### Frontend (ESLint)

```bash
# from the repository root
npm run lint
```

Uses the Next.js ESLint configuration.

---

## Coverage

```bash
cd apps/api
PYTHONPATH=. python -m pytest tests/ --cov=app --cov-report=term-missing
```

pytest-cov is included in dev dependencies.

---

## Writing new tests

1. **Place tests** in `apps/api/tests/` following the existing directory structure.
2. **Use fixtures** — `db` for database session, `client` for HTTP testing.
3. **Create test data** using factory functions or inline model creation.
4. **Assert on behavior**, not implementation details.
5. **Test error paths** — verify that invalid operations raise the correct `AppError` subclass.

### Test file convention

```
tests/
  test_health.py          # Health endpoint
  test_tools.py           # Tool routes and service
  test_jobs.py            # Job routes and lifecycle
  test_artifacts.py       # Artifact management
  test_runners.py         # Runner implementations
  test_enums.py           # Enum validation
  test_errors.py          # Error model
  conftest.py             # Shared fixtures
```
