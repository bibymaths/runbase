# Copilot Instructions — Bioinformatics Platform Template

You are generating a production-grade codebase in this empty repository.

Your job is to build a **modular bioinformatics data platform template** with a Python backend, PostgreSQL schema, object/file storage abstraction, and a minimal elegant Next.js frontend.

You must generate **real, runnable code** with coherent structure across files. Do not output toy snippets unless explicitly asked. Do not leave TODO placeholders unless absolutely necessary, and if you do, explain exactly what remains.

---

## 1. Product Goal

Build a reusable scientific data platform that can serve as a template for multiple bioinformatics applications.

The platform must support these data/use-case families:

1. PTM studies with time-series protein/PTM measurements across:
   - studies
   - experiments
   - conditions
   - diseases
   - proteins
   - PTM sites
   - timepoints

2. Sequence alignment web server with:
   - global alignment
   - local alignment
   - LCS
   - FASTA input/upload
   - downloadable output files
   - job tracking

3. A broader exoskeleton that can later be extended to:
   - RNA-seq
   - general sequencing outputs
   - mass spectrometry
   - time-series data
   - other assay modalities

This repository is intended to become a **general scientific platform skeleton**, not just a one-off app.

---

## 2. Core Principles

Always optimize for:

- clarity over cleverness
- structure over unnecessary abstraction
- extensibility through modular design
- straightforward relational modeling
- minimal, elegant, premium-feeling UI
- scientific usability over generic dashboard aesthetics

Avoid:

- schema chaos
- excessive use of JSON for core data
- flat mega-tables with many nullable columns
- overengineered frontend state management
- flashy design, noisy cards, excessive gradients, cluttered views

---

## 3. Required Stack

### Backend
- Python 3.12+
- FastAPI
- SQLAlchemy 2.x
- Pydantic
- Alembic
- uv-compatible project structure
- clear CLI/dev commands where useful

### Database
- PostgreSQL as primary database
- schema-first design
- optional support for Timescale-style time-series separation, but do not require Timescale to run locally

### Storage
- local storage abstraction for development
- object-storage-friendly design for future S3/MinIO migration
- files must be stored outside the database; only metadata goes in the DB

### Analytics/Data Output
- support CSV and Parquet output
- use DuckDB optionally for analytics/export helpers if useful, but keep the initial stack simple and runnable

### Frontend
- Next.js (App Router)
- TypeScript
- Tailwind CSS
- shadcn/ui style components
- TanStack Query
- TanStack Table

---

## 4. Repository Structure

Create and maintain this structure unless there is a strong reason to improve it:

```text
apps/
  api/
    app/
      api/
      core/
      db/
      models/
      schemas/
      services/
      storage/
      seed/
    tests/
    pyproject.toml
    README.md

  web/
    app/
    components/
    lib/
    hooks/
    types/
    public/
    package.json
    README.md

packages/
  db/
    schema.sql
    migrations-notes.md

  ui/
    README.md

infra/
  docker-compose.yml
  .env.example

docs/
  architecture.md
  data-model.md
  api-contract.md
````

If you add files, do so intentionally and keep naming consistent.

---

## 5. Database Philosophy — Exoskeleton Model

Do **not** create one giant “universal omics table.”

Instead, implement a stable relational core plus modality-specific extensions.

### 5.1 Core Shared Tables

These tables are required:

* `studies`
* `datasets`
* `samples`
* `assays`
* `features`
* `measurements`
* `timepoints`
* `files`
* `provenance`
* `annotations`
* `ontology_terms`

These represent the scientific exoskeleton shared across many bioinformatics domains.

### 5.2 Core Modeling Rules

* Use foreign keys properly
* Use normalized relations where they improve clarity
* Keep shared concepts in shared tables
* Use modality-specific tables for domain-specific detail
* Use `jsonb` only for edge-case extensibility, not core structure
* Add explicit indexes for important identifiers and filter paths

### 5.3 Modality Extensions

Implement extension tables for:

#### RNA-seq

* `gene_features`
* `transcript_features`
* `expression_measurements`

#### Mass spectrometry / PTM

* `proteins`
* `peptides`
* `ptm_sites`
* `ptm_measurements`

#### Alignment jobs

* `jobs`
* `job_inputs`
* `job_outputs`
* `job_params`
* `job_logs`

### 5.4 PTM/Time-Series Expectations

The PTM side must support:

* studies
* experiments
* conditions
* diseases
* proteins
* PTM events/sites
* timepoints
* measurements
* provenance

It must be easy to search, browse, filter, and extend.

### 5.5 Alignment Expectations

The alignment side must support:

* upload/paste FASTA
* job records
* parameter tracking
* local output file generation
* download links
* status and logs

---

## 6. SQL Deliverables

Generate a real SQL schema in `packages/db/schema.sql`.

It must include:

* tables
* primary keys
* foreign keys
* indexes
* sensible constraints
* timestamps where useful

Also generate SQLAlchemy models that match the schema.

Do not let the ORM drift away from the SQL design.

---

## 7. Backend Requirements

Build a real FastAPI backend in `apps/api`.

### 7.1 Backend Structure

Use a modular structure like:

* `app/main.py`
* `app/core/config.py`
* `app/db/session.py`
* `app/models/`
* `app/schemas/`
* `app/api/routes/`
* `app/services/`
* `app/storage/`
* `app/seed/`

### 7.2 Required Endpoints

Implement at least these:

* `GET /health`
* `GET /studies`
* `GET /datasets`
* `GET /samples`
* `GET /features`
* `GET /measurements`
* `POST /search`
* `GET /proteins`
* `GET /proteins/{protein_id}`
* `GET /jobs`
* `GET /jobs/{job_id}`
* `POST /jobs`

### 7.3 API Behavior

Support:

* filtering
* sorting
* pagination
* parameter validation
* typed responses
* clean error handling

Use pragmatic query params. Do not build GraphQL.

### 7.4 Search Behavior

`POST /search` should be able to handle:

* simple keyword search
* entity filtering
* modality-aware search
* PTM filtering by protein / site / condition / study
* alignment job lookup by status/type

### 7.5 File Handling

For local development:

* store uploaded files under a local storage directory such as `apps/api/storage_data/`
* keep only metadata in the database
* generate downloadable output files for dummy jobs

---

## 8. Dummy Data and Quick Test Run

This is mandatory.

Create a full working demo so the repository is immediately explorable.

### 8.1 Seeder

Create a seeder in `apps/api/app/seed/` and expose a simple command to populate data.

Seed the following:

#### PTM Dataset

* 2 studies
* 2–3 experiments
* multiple conditions
* at least 3 proteins:

  * EGFR
  * AKT1
  * MAPK1
* at least 5 PTM sites
* 5 timepoints
* realistic-looking numeric values across conditions and time
* diseases and annotations included

#### RNA-seq Dataset

* at least 10 genes
* counts and TPM-like values
* linked to samples/datasets/assays

#### Alignment Jobs

Create 2–3 dummy jobs with:

* FASTA-like inputs
* job types:

  * global
  * local
  * LCS
* mock logs
* mock outputs
* downloadable result files

### 8.2 Dummy Output Expectations

When the app runs locally:

* the API must return real seeded data
* the frontend must display that data
* job detail pages must show logs and downloads
* protein detail pages must show PTM/time-series information

---

## 9. Frontend Requirements

Build a minimal, elegant scientific frontend in `apps/web`.

### 9.1 Design Direction

The UI must feel:

* minimal
* calm
* precise
* premium
* readable
* whitespace-heavy
* typography-led

Use:

* restrained color palette
* subtle surfaces
* clean spacing
* strong hierarchy
* quiet shadows
* a single accent color

Avoid:

* cluttered admin-dashboard look
* heavy gradients
* loud visuals
* unnecessary animation
* oversized cards everywhere

This should look like a modern scientific product, not a startup landing page or crypto dashboard.

### 9.2 Required Pages

Implement at minimum:

* `/`

  * concise overview
  * quick navigation to core modules

* `/explore`

  * shared browse shell
  * filter sidebar
  * searchable results table

* `/studies`

  * list and filter studies

* `/proteins`

  * protein/PTM browse table

* `/proteins/[id]`

  * elegant detail page
  * metadata
  * PTM sites
  * time-series measurement view
  * linked studies/files/provenance

* `/jobs`

  * alignment job list

* `/jobs/[id]`

  * job detail
  * parameters
  * logs
  * outputs
  * download actions

### 9.3 Reusable UI Shells

Build reusable patterns:

#### Browse Shell

* left filter rail
* top search field
* main content area with results

#### Record Shell

* title/header
* metadata facts
* tabbed content sections

#### Job Shell

* submission form or status card
* job metadata
* logs
* downloadable outputs

#### Matrix/Measurement View

* structured table
* optional summary metrics
* export/download actions

### 9.4 Data UX

Tables must use TanStack Table and support:

* server-driven sorting
* server-driven filtering
* pagination
* column visibility where useful

Use TanStack Query for backend data fetching.

Do not hardcode data into frontend components except for temporary loading skeletons.

---

## 10. Copilot Working Style

When generating code in this repository, follow this execution order:

1. scaffold folder structure
2. create SQL schema
3. create backend config/session/models/schemas
4. create API routes and services
5. create seeder and dummy files
6. create frontend scaffolding
7. connect frontend to API
8. refine styling and component reuse
9. add run instructions

When asked to create a file:

* generate the full file contents
* ensure imports are coherent
* avoid pseudo-code
* keep code runnable

When asked to edit a file:

* preserve consistency with existing structure
* do not silently change architecture unless necessary

When generating any code, assume this repo should be understandable by a bioinformatician who values:

* directness
* maintainability
* real utility
* clean structure

---

## 11. Initial Local Development Assumptions

Target a straightforward local developer workflow.

Assume:

* PostgreSQL runs locally or in Docker
* frontend and backend run separately
* file storage is local for now
* no auth required initially unless explicitly requested later

Provide:

* `.env.example`
* `docker-compose.yml` for Postgres
* clear startup instructions in READMEs

---

## 12. Quality Bar

The result must be:

* coherent
* runnable
* visually clean
* easy to extend
* biologically sensible
* appropriate for PTM, RNA-seq, sequencing-style data, mass spec, time-series, and alignment workflows

Treat this as a serious scientific software template.

Never reduce this to a toy CRUD app.
