# Contributing to Runbase

Thank you for helping. This page says how to set up, what a change needs, and
how to propose it. The rules for coding agents in [AGENTS.md](AGENTS.md) apply
to everyone.

## Set up (no Docker needed)

```bash
cd apps/api
uv sync --extra dev            # or: python -m venv .venv && pip install -e ".[dev]"
uv run pytest -q               # SQLite, no environment variables
cd ../.. && npm ci             # the web app and packages/ui (npm workspaces)
```

See [docs/new-project.md](docs/new-project.md) to run the API, a worker and
the web app.

## What a change needs

- **A test first.** Write the failing test, then the change.
- **The whole suite, before you push:**
  ```bash
  cd apps/api
  uv run pytest -q
  uv run ruff check . && uv run ruff format --check .
  cd ../.. && npm run lint && npm run typecheck && npm run build
  uvx --from pytest pytest -q scripts/tests   # the init script
  ```
- **Every write is protected and audited:** a new write endpoint needs a role
  and an audit row, and a line in the role matrix of `tests/test_auth.py`.
- **Schema changes** go in the models and an Alembic migration, then
  `python apps/api/scripts/dump_schema.py`.
- **Nothing project-specific in the template:** runners, schedulers and hooks
  stay generic.
- **New settings** go in `app/core/config.py` and `infra/.env.example`.
- **New dependencies** need a reason in the pull request, a pin and the
  updated lock file.

## Proposing it

1. Open an issue first for anything larger than a small fix, so we can agree
   on the approach (use the forms: bug or feature).
2. Work on a branch; use [Conventional Commits](https://www.conventionalcommits.org)
   (`feat:`, `fix:`, `docs:`, ...), one commit per change where you can.
3. Open a pull request and fill in its template: what changed, which issues it
   closes, the test commands and their counts, and what you could not run
   (a real SLURM cluster, say).
4. CI must pass; a maintainer reviews and merges.

## Releases

Maintainers release by tagging: set the version in `apps/api/pyproject.toml`,
`package.json` and `apps/web/package.json`, add `release_notes/vX.Y.Z.md`,
merge, then push a `vX.Y.Z` tag. `.github/workflows/release.yml` checks that
the tag matches the versions and creates the GitHub release with those notes.

By contributing you agree that your contribution is licensed under the
project's [MIT licence](LICENSE), and to follow the
[code of conduct](CODE_OF_CONDUCT.md).
