## What changed

<!-- What and why; where it follows studybase or differs on purpose. -->

Closes #

## Tests

<!-- The exact commands and their counts (passed, failed, skipped). -->

| Command | Result |
|---|---|
| `cd apps/api && uv run pytest -q` | |
| `uv run ruff check . && uv run ruff format --check .` | |
| `npm run lint && npm run typecheck && npm run build` | |

## Not run

<!-- e.g. PostgreSQL locally, a real SLURM cluster, real S3, the Docker stack, a browser against the live API. -->

## Checklist

- [ ] Tests written first; the whole suite passes
- [ ] New write endpoints need a role, record an audit row and are in the role matrix (`tests/test_auth.py`)
- [ ] Schema changes: models, an Alembic migration, `schema.sql` regenerated
- [ ] Nothing project-specific in the template
- [ ] New settings are in `infra/.env.example`; new dependencies have a reason, a pin and the lock file
