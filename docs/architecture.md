# Architecture

## Overview

BioPlat is a modular bioinformatics data platform built to support multiple experimental modalities from a single coherent codebase.

```
Browser (Next.js)
      │
      ▼  HTTP/REST
FastAPI (Python 3.12)
      │
      ▼
PostgreSQL 16
      │
      ▼
Local filesystem  (→ S3/MinIO in production)
```

## Backend

- **FastAPI** — async REST API, typed via Pydantic schemas
- **SQLAlchemy 2.x** — ORM with explicit model definitions matching the SQL schema
- **Alembic** — schema migrations
- **pydantic-settings** — config from `.env` file
- **Storage abstraction** — `LocalStorageBackend` (swap for S3 backend with same interface)

## Frontend

- **Next.js 15.2.9** App Router — file-based routing
- **TanStack Query** — server state and caching
- **TanStack Table** — data grid with sort, filter, pagination
- **Tailwind CSS** — utility-first styling
- **shadcn/ui-style components** — hand-authored, Tailwind-based

## Data model layers

```
Core exoskeleton
  studies → datasets → samples → assays → measurements
                                            │
                      ┌─────────────────────┤
                      │                     │
               PTM extension          RNA-seq extension
               proteins               gene_features
               ptm_sites              expression_measurements
               ptm_measurements

Jobs extension (orthogonal)
  jobs → job_inputs / job_outputs / job_params / job_logs
```

## Deployment (production, future)

- API: containerised FastAPI behind nginx/caddy
- Database: managed PostgreSQL (e.g. RDS, Cloud SQL)
- Storage: S3 or MinIO (swap `LocalStorageBackend`)
- Frontend: Vercel or static export behind CDN
