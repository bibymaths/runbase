-- =============================================================================
-- BioPlat Database Schema
-- PostgreSQL 15+
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Extensions
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- ---------------------------------------------------------------------------
-- Core / Exoskeleton
-- ---------------------------------------------------------------------------

CREATE TABLE studies (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        VARCHAR(255) NOT NULL,
    description TEXT,
    organism    VARCHAR(100),
    modality    VARCHAR(50),           -- ptm | rnaseq | ms | alignment
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_studies_modality   ON studies (modality);
CREATE INDEX idx_studies_organism   ON studies (organism);
CREATE INDEX idx_studies_name_trgm  ON studies USING gin (name gin_trgm_ops);


CREATE TABLE datasets (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    study_id    UUID NOT NULL REFERENCES studies (id) ON DELETE CASCADE,
    name        VARCHAR(255) NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_datasets_study_id ON datasets (study_id);


CREATE TABLE samples (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    dataset_id  UUID NOT NULL REFERENCES datasets (id) ON DELETE CASCADE,
    name        VARCHAR(255) NOT NULL,
    condition   VARCHAR(100),
    disease     VARCHAR(200),
    organism    VARCHAR(100),
    metadata    JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_samples_dataset_id ON samples (dataset_id);
CREATE INDEX idx_samples_condition  ON samples (condition);


CREATE TABLE assays (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    sample_id   UUID NOT NULL REFERENCES samples (id) ON DELETE CASCADE,
    assay_type  VARCHAR(100) NOT NULL,   -- ms | rnaseq | wes | chip …
    platform    VARCHAR(200),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_assays_sample_id   ON assays (sample_id);
CREATE INDEX idx_assays_assay_type  ON assays (assay_type);


CREATE TABLE features (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    feature_type VARCHAR(50) NOT NULL,   -- gene | protein | ptm_site …
    name         VARCHAR(255) NOT NULL,
    accession    VARCHAR(100),
    description  TEXT
);

CREATE INDEX idx_features_feature_type ON features (feature_type);
CREATE INDEX idx_features_accession    ON features (accession);


CREATE TABLE timepoints (
    id    UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    label VARCHAR(100) NOT NULL,
    value DOUBLE PRECISION,
    unit  VARCHAR(50)
);


CREATE TABLE measurements (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    assay_id     UUID NOT NULL REFERENCES assays (id) ON DELETE CASCADE,
    feature_id   UUID NOT NULL REFERENCES features (id) ON DELETE CASCADE,
    timepoint_id UUID REFERENCES timepoints (id) ON DELETE SET NULL,
    value        DOUBLE PRECISION,
    unit         VARCHAR(50),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_measurements_assay_id     ON measurements (assay_id);
CREATE INDEX idx_measurements_feature_id   ON measurements (feature_id);
CREATE INDEX idx_measurements_timepoint_id ON measurements (timepoint_id);


CREATE TABLE files (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    dataset_id   UUID REFERENCES datasets (id) ON DELETE SET NULL,
    filename     VARCHAR(500) NOT NULL,
    storage_path VARCHAR(1000) NOT NULL,
    content_type VARCHAR(200),
    size_bytes   BIGINT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_files_dataset_id ON files (dataset_id);


CREATE TABLE provenance (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_type VARCHAR(100) NOT NULL,
    entity_id   VARCHAR(36) NOT NULL,
    action      VARCHAR(100) NOT NULL,
    actor       VARCHAR(200),
    detail      JSONB,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_provenance_entity ON provenance (entity_type, entity_id);


CREATE TABLE ontology_terms (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ontology    VARCHAR(50) NOT NULL,   -- GO | DOID | CHEBI | EFO …
    accession   VARCHAR(100) NOT NULL,
    label       VARCHAR(500) NOT NULL,
    description TEXT,
    UNIQUE (ontology, accession)
);

CREATE INDEX idx_ontology_terms_ontology ON ontology_terms (ontology);


CREATE TABLE annotations (
    id               UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    study_id         UUID REFERENCES studies (id) ON DELETE CASCADE,
    entity_type      VARCHAR(100) NOT NULL,
    entity_id        VARCHAR(36) NOT NULL,
    key              VARCHAR(200) NOT NULL,
    value            TEXT NOT NULL,
    ontology_term_id UUID REFERENCES ontology_terms (id) ON DELETE SET NULL
);

CREATE INDEX idx_annotations_entity  ON annotations (entity_type, entity_id);
CREATE INDEX idx_annotations_key     ON annotations (key);
CREATE INDEX idx_annotations_study   ON annotations (study_id);


-- ---------------------------------------------------------------------------
-- PTM / Mass Spectrometry extension
-- ---------------------------------------------------------------------------

CREATE TABLE proteins (
    id          VARCHAR(36) PRIMARY KEY,
    uniprot_id  VARCHAR(20) UNIQUE,
    gene_name   VARCHAR(100),
    name        VARCHAR(500) NOT NULL,
    organism    VARCHAR(100),
    sequence    TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_proteins_uniprot_id ON proteins (uniprot_id);
CREATE INDEX idx_proteins_gene_name  ON proteins (gene_name);


CREATE TABLE peptides (
    id         VARCHAR(36) PRIMARY KEY,
    protein_id VARCHAR(36) NOT NULL REFERENCES proteins (id) ON DELETE CASCADE,
    sequence   VARCHAR(500) NOT NULL,
    start_pos  INTEGER,
    end_pos    INTEGER
);

CREATE INDEX idx_peptides_protein_id ON peptides (protein_id);


CREATE TABLE ptm_sites (
    id           VARCHAR(36) PRIMARY KEY,
    protein_id   VARCHAR(36) NOT NULL REFERENCES proteins (id) ON DELETE CASCADE,
    peptide_id   VARCHAR(36) REFERENCES peptides (id) ON DELETE SET NULL,
    residue      VARCHAR(5) NOT NULL,       -- S | T | Y | K …
    position     INTEGER NOT NULL,
    modification VARCHAR(100) NOT NULL,     -- Phospho | Ubiquitin | Acetyl …
    description  TEXT
);

CREATE INDEX idx_ptm_sites_protein_id   ON ptm_sites (protein_id);
CREATE INDEX idx_ptm_sites_modification ON ptm_sites (modification);


CREATE TABLE ptm_measurements (
    id           VARCHAR(36) PRIMARY KEY,
    ptm_site_id  VARCHAR(36) NOT NULL REFERENCES ptm_sites (id) ON DELETE CASCADE,
    assay_id     UUID NOT NULL REFERENCES assays (id) ON DELETE CASCADE,
    timepoint_id UUID REFERENCES timepoints (id) ON DELETE SET NULL,
    condition    VARCHAR(200),
    value        DOUBLE PRECISION,
    log2_ratio   DOUBLE PRECISION,
    p_value      DOUBLE PRECISION,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ptm_measurements_ptm_site  ON ptm_measurements (ptm_site_id);
CREATE INDEX idx_ptm_measurements_assay     ON ptm_measurements (assay_id);
CREATE INDEX idx_ptm_measurements_condition ON ptm_measurements (condition);


-- ---------------------------------------------------------------------------
-- RNA-seq extension
-- ---------------------------------------------------------------------------

CREATE TABLE gene_features (
    id                    VARCHAR(36) PRIMARY KEY,
    feature_id            UUID REFERENCES features (id) ON DELETE SET NULL,
    ensembl_id            VARCHAR(50) UNIQUE,
    gene_name             VARCHAR(100) NOT NULL,
    chromosome            VARCHAR(50),
    start_pos             INTEGER,
    end_pos               INTEGER,
    strand                CHAR(1),
    biotype               VARCHAR(100),
    description           TEXT
);

CREATE INDEX idx_gene_features_ensembl   ON gene_features (ensembl_id);
CREATE INDEX idx_gene_features_gene_name ON gene_features (gene_name);


CREATE TABLE transcript_features (
    id                       VARCHAR(36) PRIMARY KEY,
    gene_id                  VARCHAR(36) NOT NULL REFERENCES gene_features (id) ON DELETE CASCADE,
    ensembl_transcript_id    VARCHAR(50) UNIQUE,
    transcript_name          VARCHAR(100),
    biotype                  VARCHAR(100),
    length_bp                INTEGER
);

CREATE INDEX idx_transcript_gene_id ON transcript_features (gene_id);


CREATE TABLE expression_measurements (
    id           VARCHAR(36) PRIMARY KEY,
    gene_id      VARCHAR(36) NOT NULL REFERENCES gene_features (id) ON DELETE CASCADE,
    assay_id     UUID NOT NULL REFERENCES assays (id) ON DELETE CASCADE,
    timepoint_id UUID REFERENCES timepoints (id) ON DELETE SET NULL,
    raw_count    INTEGER,
    tpm          DOUBLE PRECISION,
    fpkm         DOUBLE PRECISION,
    log2_cpm     DOUBLE PRECISION,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_expr_gene_id  ON expression_measurements (gene_id);
CREATE INDEX idx_expr_assay_id ON expression_measurements (assay_id);


-- ---------------------------------------------------------------------------
-- Alignment Jobs extension
-- ---------------------------------------------------------------------------

CREATE TABLE jobs (
    id         VARCHAR(36) PRIMARY KEY,
    job_type   VARCHAR(50) NOT NULL,    -- global | local | lcs
    status     VARCHAR(50) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_jobs_status   ON jobs (status);
CREATE INDEX idx_jobs_job_type ON jobs (job_type);


CREATE TABLE job_inputs (
    id             VARCHAR(36) PRIMARY KEY,
    job_id         VARCHAR(36) NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    label          VARCHAR(200) NOT NULL,
    content_type   VARCHAR(100),
    storage_path   VARCHAR(1000),
    inline_content TEXT
);

CREATE INDEX idx_job_inputs_job_id ON job_inputs (job_id);


CREATE TABLE job_outputs (
    id           VARCHAR(36) PRIMARY KEY,
    job_id       VARCHAR(36) NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    filename     VARCHAR(500) NOT NULL,
    storage_path VARCHAR(1000) NOT NULL,
    content_type VARCHAR(200),
    size_bytes   BIGINT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_outputs_job_id ON job_outputs (job_id);


CREATE TABLE job_params (
    id     VARCHAR(36) PRIMARY KEY,
    job_id VARCHAR(36) NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    key    VARCHAR(200) NOT NULL,
    value  TEXT NOT NULL
);

CREATE INDEX idx_job_params_job_id ON job_params (job_id);


CREATE TABLE job_logs (
    id         VARCHAR(36) PRIMARY KEY,
    job_id     VARCHAR(36) NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    sequence   INTEGER NOT NULL DEFAULT 0,
    level      VARCHAR(20) NOT NULL DEFAULT 'INFO',
    message    TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_job_logs_job_id   ON job_logs (job_id);
CREATE INDEX idx_job_logs_sequence ON job_logs (job_id, sequence);
