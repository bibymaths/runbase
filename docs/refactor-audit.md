# AlgoCell Refactor Audit — Deletion-First Cleanup Pass

**Date:** 2026-03-26

This document records the results of auditing the repository against the AlgoCell
computation-job platform brief and cleaning up residual references to the old
bioinformatics / scientific-data-platform scope.

---

## What was removed or rewritten

### Documentation changes

| File | Change |
|---|---|
| `README.md` | Rewritten to a minimal AlgoCell overview with core-concept table; removed generic "scientific computation" framing |
| `apps/web/README.md` | Renamed from "BioPlat Web" → "AlgoCell Web"; removed stale page routes (`/studies`, `/proteins`, `/proteins/[id]`, `/explore`); updated page table to match actual frontend routes |
| `packages/ui/README.md` | Renamed package from `@bioplat/ui` → `@algocell/ui` |
| `packages/ui/components/card.tsx` | Replaced JSDoc usage example referencing "Protein Detail / EGFR · Homo sapiens" with a job-oriented example |
| `packages/ui/index.ts` | Renamed package from `@bioplat/ui` → `@algocell/ui` in module docstring |
| `packages/ui/theme.ts` | Renamed from "BioPlat visual system" → "AlgoCell visual system" in docstring |

### Old scientific scope — already removed in prior refactors

The following domain code was present in earlier commits but had **already been deleted**
before this audit. They are listed here for completeness:

- **Models:** `core.py` (Study, Dataset, Sample, Assay, Feature, Measurement, Timepoint, File,
  Provenance, Annotation, OntologyTerm), `ptm.py` (Protein, Peptide, PtmSite, PtmMeasurement),
  `rnaseq.py` (GeneFeature, TranscriptFeature, ExpressionMeasurement)
- **Routes:** `studies.py`, `proteins.py`, `data.py`, `search.py`
- **Schemas:** `study.py`, `protein.py`, `data.py`, `search.py`
- **Services:** `study_service.py`, `protein_service.py`, `data_service.py`, `search_service.py`
- **Seed data:** `seed/demo_data.py`, `seed/seeder.py` and related fixtures
- **Frontend pages:** `/studies`, `/explore`, `/proteins`, `/proteins/[id]`
- **SQL tables:** All core-shared and modality-extension tables (studies, datasets, samples,
  assays, features, measurements, timepoints, files, provenance, annotations, ontology_terms,
  proteins, peptides, ptm_sites, ptm_measurements, gene_features, transcript_features,
  expression_measurements)
- **Docs:** `docs/architecture.md`, `docs/data-model.md`, `docs/api-contract.md`

---

## What was preserved

All of the following are part of the AlgoCell computation-job platform and remain unchanged:

### Backend (apps/api)

- **Models:** `user.py`, `tool.py`, `job.py`, `artifact.py`, `settings.py`, `base.py`
- **Routes:** `health.py`, `auth.py`, `tools.py`, `jobs.py`, `artifacts.py`, `admin.py`, `preferences.py`
- **Schemas:** `common.py`, `user.py`, `tool.py`, `job.py`, `artifact.py`, `settings.py`
- **Services:** `job_service.py`, `tool_service.py`, `log_service.py`, `artifact_service.py`
- **Runners:** `base.py`, `local_runner.py`, `python_pypi.py`, `python_submodule.py`, `cpp_binary.py`, `cpp_submodule.py`, `command.py`, `registry.py`
- **Schedulers:** `base.py`, `local_scheduler.py`, `slurm_adapter.py`
- **Workers:** `__init__.py`, `__main__.py`
- **Storage:** `local.py`
- **Auth:** `__init__.py`
- **Core:** `config.py`, `errors.py`
- **DB:** `session.py`
- **Tests:** `conftest.py`, `test_api.py`, `test_execution.py` (67 tests, all passing)

### Frontend (apps/web)

- **Pages:** `/` (home), `/jobs`, `/jobs/new`, `/jobs/[id]`, `/tools`, `/tools/[slug]`, `/settings`, `/admin`, `/login`
- **Components:** `button.tsx`, `data-table.tsx`, `filter-button.tsx`, `input.tsx`, `pagination.tsx`, `notification-context.tsx`
- **Hooks:** `use-jobs.ts`, `use-tools.ts`, `use-preferences.ts`
- **Lib:** `api.ts`, `utils.ts`
- **Types:** `types/index.ts`

### Infrastructure

- `infra/docker-compose.yml` — PostgreSQL via Docker
- `infra/.env.example` — environment template
- `packages/db/schema.sql` — AlgoCell-only schema (users, tools, tool_versions, jobs, job_inputs, job_events, job_logs, job_results, artifacts, app_settings, user_preferences)
- `packages/db/migrations-notes.md`

### Tool examples

- `tools/examples/python-pypi/`
- `tools/examples/python-submodule/`
- `tools/examples/cpp-binary/`
- `tools/examples/cpp-submodule/`

---

## What still needs refactor

| Area | Item | Notes |
|---|---|---|
| Copilot instructions | `.github/copilot-instructions.md` | Still contains the old bioinformatics platform template instructions (PTM, RNA-seq, studies, proteins, modalities, exoskeleton model, etc.). Should be rewritten to match the AlgoCell computation-job scope. Not modified in this pass; Copilot instruction files will be updated in a dedicated policy/instructions refactor. |
| Auth | `apps/api/app/api/routes/auth.py` and `apps/api/app/auth/__init__.py` | Stub-only; no real JWT or session auth is implemented yet |
| Seed data | `apps/api/app/seed/__init__.py` | Empty module; no demo tools or jobs are seeded |
| Frontend login | `apps/web/app/login/page.tsx` | Stub form with no backend integration |
| Workers | `apps/api/app/workers/` | Entry point exists but no production-grade background worker loop |
| SLURM scheduler | `apps/api/app/schedulers/slurm_adapter.py` | Generates commands but does not execute them; placeholder for HPC integration |
| Shared UI package | `packages/ui/` | Placeholder with minimal components; not wired into the web app |
