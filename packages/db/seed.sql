-- =============================================================================
-- BioPlat — Reference / Seed Data
-- PostgreSQL 15+
--
-- Run against an already-migrated schema (schema.sql applied first):
--
--   psql "$DATABASE_URL" -f seed.sql
--
-- -- Or via the Python client utility (run from packages/db/):
--
--   cd packages/db
--   python -c "from client import execute_sql_file; execute_sql_file('seed.sql')"
--
-- This file inserts a minimal reference dataset useful for local development
-- and smoke-testing.  It is idempotent: rows are inserted only if they do not
-- already exist (ON CONFLICT DO NOTHING).
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Ontology terms (reference vocabulary)
-- ---------------------------------------------------------------------------

INSERT INTO ontology_terms (id, ontology, accession, label, description)
VALUES
    (uuid_generate_v4(), 'GO',   'GO:0006468',  'protein phosphorylation',
     'The process of introducing a phosphate group into a protein.'),
    (uuid_generate_v4(), 'GO',   'GO:0004672',  'protein kinase activity',
     'Catalysis of the transfer of a phosphate group to a protein.'),
    (uuid_generate_v4(), 'DOID', 'DOID:162',    'cancer',
     'A disease of cellular proliferation.'),
    (uuid_generate_v4(), 'DOID', 'DOID:10652',  'Alzheimer disease',
     'A progressive, neurodegenerative disease.'),
    (uuid_generate_v4(), 'EFO',  'EFO:0000400', 'diabetes mellitus',
     'A heterogeneous group of disorders of carbohydrate metabolism.')
ON CONFLICT (ontology, accession) DO NOTHING;

-- ---------------------------------------------------------------------------
-- Studies
-- ---------------------------------------------------------------------------

INSERT INTO studies (id, name, description, organism, modality)
VALUES
    ('00000000-0000-0000-0000-000000000001',
     'Demo PTM Study',
     'Reference PTM time-series study for local development.',
     'Homo sapiens', 'ptm'),
    ('00000000-0000-0000-0000-000000000002',
     'Demo RNA-seq Study',
     'Reference RNA-seq study for local development.',
     'Homo sapiens', 'rnaseq')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Datasets
-- ---------------------------------------------------------------------------

INSERT INTO datasets (id, study_id, name, description)
VALUES
    ('00000000-0000-0000-0000-000000000010',
     '00000000-0000-0000-0000-000000000001',
     'PTM Dataset A', 'Primary PTM measurement dataset.'),
    ('00000000-0000-0000-0000-000000000011',
     '00000000-0000-0000-0000-000000000002',
     'RNA-seq Dataset A', 'Primary RNA-seq count dataset.')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Samples
-- ---------------------------------------------------------------------------

INSERT INTO samples (id, dataset_id, name, condition, disease, organism)
VALUES
    ('00000000-0000-0000-0000-000000000020',
     '00000000-0000-0000-0000-000000000010',
     'Sample-PTM-001', 'treated', 'cancer', 'Homo sapiens'),
    ('00000000-0000-0000-0000-000000000021',
     '00000000-0000-0000-0000-000000000010',
     'Sample-PTM-002', 'control', NULL, 'Homo sapiens'),
    ('00000000-0000-0000-0000-000000000022',
     '00000000-0000-0000-0000-000000000011',
     'Sample-RNAseq-001', 'treated', NULL, 'Homo sapiens')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Assays
-- ---------------------------------------------------------------------------

INSERT INTO assays (id, sample_id, assay_type, platform)
VALUES
    ('00000000-0000-0000-0000-000000000030',
     '00000000-0000-0000-0000-000000000020',
     'ms', 'Orbitrap Fusion Lumos'),
    ('00000000-0000-0000-0000-000000000031',
     '00000000-0000-0000-0000-000000000021',
     'ms', 'Orbitrap Fusion Lumos'),
    ('00000000-0000-0000-0000-000000000032',
     '00000000-0000-0000-0000-000000000022',
     'rnaseq', 'Illumina NovaSeq 6000')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Proteins  (VARCHAR(36) PK — not UUID type)
-- Human-readable string IDs (e.g. "EGFR-HUMAN") are used for proteins because
-- they map directly to standard UniProt/gene identifiers and are easier to
-- cross-reference in scripts, exports, and external tools without a lookup.
-- ---------------------------------------------------------------------------

INSERT INTO proteins (id, uniprot_id, gene_name, name, organism)
VALUES
    ('EGFR-HUMAN',  'P00533', 'EGFR',  'Epidermal growth factor receptor', 'Homo sapiens'),
    ('AKT1-HUMAN',  'P31749', 'AKT1',  'RAC-alpha serine/threonine-protein kinase', 'Homo sapiens'),
    ('MAPK1-HUMAN', 'P28482', 'MAPK1', 'Mitogen-activated protein kinase 1', 'Homo sapiens')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- PTM sites
-- ---------------------------------------------------------------------------

INSERT INTO ptm_sites (id, protein_id, residue, position, modification)
VALUES
    ('EGFR-Y1068',  'EGFR-HUMAN',  'Y', 1068, 'Phospho'),
    ('EGFR-Y1173',  'EGFR-HUMAN',  'Y', 1173, 'Phospho'),
    ('AKT1-S473',   'AKT1-HUMAN',  'S',  473, 'Phospho'),
    ('MAPK1-T185',  'MAPK1-HUMAN', 'T',  185, 'Phospho'),
    ('MAPK1-Y187',  'MAPK1-HUMAN', 'Y',  187, 'Phospho')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Timepoints
-- ---------------------------------------------------------------------------

INSERT INTO timepoints (id, label, value, unit)
VALUES
    ('00000000-0000-0000-0000-000000000040', '0 min',   0,  'min'),
    ('00000000-0000-0000-0000-000000000041', '15 min',  15, 'min'),
    ('00000000-0000-0000-0000-000000000042', '30 min',  30, 'min'),
    ('00000000-0000-0000-0000-000000000043', '60 min',  60, 'min'),
    ('00000000-0000-0000-0000-000000000044', '120 min', 120,'min')
ON CONFLICT DO NOTHING;

-- ---------------------------------------------------------------------------
-- Alignment jobs (reference entries for smoke-testing)
-- ---------------------------------------------------------------------------

INSERT INTO jobs (id, job_type, status)
VALUES
    ('job-demo-global', 'global', 'completed'),
    ('job-demo-local',  'local',  'completed'),
    ('job-demo-lcs',    'lcs',    'completed')
ON CONFLICT DO NOTHING;

INSERT INTO job_params (id, job_id, key, value)
VALUES
    ('jp-001', 'job-demo-global', 'match_score',    '2'),
    ('jp-002', 'job-demo-global', 'mismatch_score', '-1'),
    ('jp-003', 'job-demo-local',  'gap_open',       '-2'),
    ('jp-004', 'job-demo-lcs',    'algorithm',      'dp')
ON CONFLICT DO NOTHING;

INSERT INTO job_logs (id, job_id, sequence, level, message)
VALUES
    ('jl-001', 'job-demo-global', 1, 'INFO', 'Job started.'),
    ('jl-002', 'job-demo-global', 2, 'INFO', 'Alignment completed successfully.'),
    ('jl-003', 'job-demo-local',  1, 'INFO', 'Job started.'),
    ('jl-004', 'job-demo-local',  2, 'INFO', 'Local alignment finished.'),
    ('jl-005', 'job-demo-lcs',    1, 'INFO', 'Job started.'),
    ('jl-006', 'job-demo-lcs',    2, 'INFO', 'LCS computed.')
ON CONFLICT DO NOTHING;
