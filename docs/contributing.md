# Contributing

Guidelines for contributing to Runbase.

---

## Development setup

See [Deployment — Local development](deployment.md) for environment setup instructions.

---

## Code style

### Python

- **Formatter/linter:** Ruff (configured in `apps/api/pyproject.toml`)
- **Target:** Python 3.12+
- **Line length:** 100 characters
- **Import sorting:** enforced by Ruff (`isort` rules)
- **Modern syntax:** enforced by Ruff (`pyupgrade` rules)

Run before committing:

```bash
cd apps/api
ruff check .
ruff format .
```

### TypeScript

- **Linter:** ESLint with Next.js configuration
- **Type checking:** strict mode via `tsconfig.json`

Run before committing:

```bash
# from the repository root
npm run lint
npm run typecheck
```

### SQL

- Use uppercase for SQL keywords (`CREATE TABLE`, `NOT NULL`, `DEFAULT`)
- Use lowercase for column and table names
- Add explicit indexes for foreign keys and common filter paths
- Use `CHECK` constraints instead of PostgreSQL `ENUM` types

---

## Project structure conventions

### Backend (`apps/api/`)

| Directory | Contains |
|---|---|
| `app/api/routes/` | FastAPI router modules — HTTP concerns only |
| `app/services/` | Business logic as stateless functions |
| `app/repositories/` | Data-access wrappers around SQLAlchemy queries |
| `app/models/` | SQLAlchemy ORM models |
| `app/schemas/` | Pydantic request/response schemas |
| `app/runners/` | Tool execution backends |
| `app/schedulers/` | Job dispatch orchestrators |
| `app/core/` | Config, enums, error definitions |
| `app/storage/` | File storage abstraction |
| `tests/` | pytest test suite |

### Frontend (`apps/web/`)

| Directory | Contains |
|---|---|
| `app/` | Next.js pages (App Router) |
| `components/ui/` | Reusable UI components |
| `components/providers/` | Context providers |
| `hooks/` | React Query hooks |
| `lib/` | API client and utilities |
| `types/` | TypeScript interfaces |

---

## Commit conventions

Use clear, descriptive commit messages:

```
feat: add SLURM job submission
fix: correct log chunk ordering in SSE stream
docs: update API contract for artifact endpoints
refactor: extract runner registry into separate module
test: add coverage for job retry logic
```

---

## Adding a new API endpoint

1. **Define the Pydantic schema** in `app/schemas/`.
2. **Implement the service function** in `app/services/`. Services take `db: Session` as the first argument.
3. **Add the route** in `app/api/routes/`. Routes handle HTTP parsing and delegate to services.
4. **Write tests** in `tests/`. Use the `client` fixture for route tests, `db` fixture for service tests.
5. **Run the linter and tests:**

```bash
cd apps/api
ruff check .
PYTHONPATH=. python -m pytest tests/ -v
```

---

## Adding a new runner

1. **Create a runner class** in `app/runners/` extending `BaseRunner`.
2. **Implement** `prepare_workdir`, `render_command`, `collect_artifacts`, and `execute`.
3. **Register** in `app/runners/registry.py`:

```python
register_runner("python", "conda", MyCondaRunner)
```

4. **Add the install mode** to `InstallMode` in `app/core/enums.py`.
5. **Update the database** `CHECK` constraint: change it in the model and write an Alembic migration, then regenerate `packages/db/schema.sql` (`python apps/api/scripts/dump_schema.py`).
6. **Write tests** covering the new runner's lifecycle.

See [Tool Integration](tool-integration.md) for the full runner contract.

---

## Adding a new frontend page

1. **Create the page** in `apps/web/app/{route}/page.tsx`.
2. **Add React Query hooks** in `hooks/` if new API calls are needed.
3. **Add API client methods** in `lib/api.ts`.
4. **Add TypeScript types** in `types/index.ts`.
5. **Update navigation** in `app/layout.tsx` if the page should appear in the nav bar.
6. **Run checks:**

```bash
# from the repository root
npm run typecheck
npm run lint
```

---

## Pull request checklist

- [ ] Code follows existing style conventions
- [ ] New code has tests
- [ ] All tests pass (`pytest` and `npm run typecheck`)
- [ ] Linters pass (`ruff check .` and `npm run lint`)
- [ ] Database schema changes come with an Alembic migration, and `packages/db/schema.sql` is regenerated
- [ ] API changes are documented in `docs/api-reference.md`
- [ ] No secrets or credentials in committed code
