# Data Model

## Core tables (exoskeleton)

| Table | Purpose |
|---|---|
| `studies` | Top-level scientific study record |
| `datasets` | One or more datasets per study |
| `samples` | Biological samples within a dataset |
| `assays` | Assay / experiment per sample (MS, RNA-seq, …) |
| `features` | Generic feature catalogue (gene, protein, site) |
| `timepoints` | Named timepoints for time-series data |
| `measurements` | Numeric measurement linking assay × feature × timepoint |
| `files` | File metadata; actual content stored outside DB |
| `provenance` | Audit log for entity changes |
| `annotations` | Flexible key-value annotation with optional ontology link |
| `ontology_terms` | Ontology terms (GO, DOID, CHEBI, EFO, …) |

## PTM / Mass spectrometry extension

| Table | Purpose |
|---|---|
| `proteins` | Protein catalogue (UniProt-aligned) |
| `peptides` | Detected peptides, linked to protein |
| `ptm_sites` | PTM site per protein residue + position |
| `ptm_measurements` | Quantitative PTM data per site × assay × timepoint × condition |

## RNA-seq extension

| Table | Purpose |
|---|---|
| `gene_features` | Gene metadata (Ensembl-aligned) |
| `transcript_features` | Transcript isoforms per gene |
| `expression_measurements` | Raw count, TPM, FPKM, log2CPM per gene × assay |

## Alignment jobs extension

| Table | Purpose |
|---|---|
| `jobs` | Job record with type and status |
| `job_inputs` | Input sequences (inline or stored) |
| `job_outputs` | Output file metadata |
| `job_params` | Alignment parameters |
| `job_logs` | Ordered log messages |

## Design principles

- No mega-tables with nullable columns for every modality
- Modality-specific tables extend the core via foreign keys to `assays` / `features`
- `jsonb` used only for genuinely open-ended extensibility (`samples.metadata`, `provenance.detail`)
- All timestamps are `TIMESTAMPTZ`
- UUIDs as primary keys throughout
