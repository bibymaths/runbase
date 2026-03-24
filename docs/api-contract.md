# API Contract

Base URL: `http://localhost:8000`

## Health

### `GET /health`

```json
{ "status": "ok" }
```

---

## Studies

### `GET /studies`

Query params: `modality`, `organism`, `page` (default 1), `page_size` (default 20)

Returns: `Page<Study>`

### `GET /studies/datasets`

Query params: `study_id`, `page`, `page_size`

Returns: `Page<Dataset>`

### `GET /studies/samples`

Query params: `dataset_id`, `condition`, `page`, `page_size`

Returns: `Page<Sample>`

---

## Features & Measurements

### `GET /features`

Query params: `feature_type`, `page`, `page_size`

### `GET /measurements`

Query params: `assay_id`, `feature_id`, `page`, `page_size`

---

## Proteins

### `GET /proteins`

Query params: `gene_name`, `organism`, `page`, `page_size`

Returns: `Page<Protein>`

### `GET /proteins/{protein_id}`

Returns: `ProteinDetail` (includes `ptm_sites[]`)

---

## Jobs

### `GET /jobs`

Query params: `job_type`, `status`, `page`, `page_size`

Returns: `Page<Job>`

### `GET /jobs/{job_id}`

Returns: `JobDetail` (includes `params[]`, `logs[]`, `outputs[]`)

### `POST /jobs`

Body:

```json
{
  "job_type": "global",
  "sequence_a": ">seq_a\nMKTLLLT…",
  "sequence_b": ">seq_b\nMKTLLLT…",
  "params": { "gap_open": "10" }
}
```

Returns: `Job` (201 Created)

---

## Search

### `POST /search`

Body:

```json
{
  "query": "EGFR",
  "entity_type": "protein",
  "modality": null,
  "condition": null,
  "study_id": null,
  "status": null,
  "page": 1,
  "page_size": 20
}
```

Returns:

```json
{
  "items": [
    { "id": "…", "entity_type": "protein", "title": "…", "subtitle": "EGFR", "url": null }
  ],
  "total": 1,
  "page": 1,
  "page_size": 20
}
```

---

## Static files

`GET /files/{storage_path}` — serves stored files (uploads, job outputs)

---

## Common types

```typescript
interface Page<T> {
  items: T[];
  meta: { total: number; page: number; page_size: number };
}
```

All errors return `{ "detail": "…" }` with the appropriate HTTP status code.
