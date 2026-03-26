-- ============================================================================
-- AlgoCell — Computation-Job Platform Schema
-- PostgreSQL 15+
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- ── Users ──────────────────────────────────────────────────────────────────

CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    email           VARCHAR(320) NOT NULL UNIQUE,
    hashed_password TEXT         NOT NULL,
    display_name    VARCHAR(200),
    role            VARCHAR(10)  NOT NULL DEFAULT 'user'
                        CHECK (role IN ('admin', 'user', 'viewer')),
    is_active       BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX ix_users_email      ON users (email);
CREATE INDEX ix_users_created_at ON users (created_at);

-- ── Tools ──────────────────────────────────────────────────────────────────

CREATE TABLE tools (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug                    VARCHAR(120) NOT NULL UNIQUE,
    name                    VARCHAR(200) NOT NULL,
    description             TEXT,
    runtime_type            VARCHAR(20) NOT NULL
                                CHECK (runtime_type IN ('python', 'cpp')),
    install_mode            VARCHAR(20) NOT NULL
                                CHECK (install_mode IN ('submodule', 'pypi', 'binary')),
    source_reference        TEXT,
    package_name            VARCHAR(200),
    executable_path         TEXT,
    entrypoint              TEXT,
    version                 VARCHAR(50),
    default_command_template TEXT,
    input_schema_json       JSONB,
    output_schema_json      JSONB,
    artifact_rules_json     JSONB,
    resource_defaults_json  JSONB,
    is_active               BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_tools_slug       ON tools (slug);
CREATE INDEX ix_tools_created_at ON tools (created_at);

-- ── Tool versions ──────────────────────────────────────────────────────────

CREATE TABLE tool_versions (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tool_id                 UUID         NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
    version_label           VARCHAR(50)  NOT NULL,
    install_manifest_json   JSONB,
    command_template        TEXT,
    compatibility_notes     TEXT,
    created_at              TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX ix_tool_versions_tool_id    ON tool_versions (tool_id);
CREATE INDEX ix_tool_versions_created_at ON tool_versions (created_at);

-- ── Jobs ───────────────────────────────────────────────────────────────────

CREATE TABLE jobs (
    id                  UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    public_id           VARCHAR(12)  NOT NULL UNIQUE,
    user_id             UUID         REFERENCES users(id) ON DELETE SET NULL,
    tool_id             UUID         NOT NULL REFERENCES tools(id) ON DELETE RESTRICT,
    tool_version_id     UUID         REFERENCES tool_versions(id) ON DELETE SET NULL,
    status              VARCHAR(20)  NOT NULL DEFAULT 'pending'
                            CHECK (status IN (
                                'pending', 'queued', 'running',
                                'succeeded', 'failed', 'cancelled', 'timed_out'
                            )),
    submit_source       VARCHAR(50),
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    queued_at           TIMESTAMPTZ,
    started_at          TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ,
    cancelled_at        TIMESTAMPTZ,
    timeout_seconds     INT,
    retry_count         INT          NOT NULL DEFAULT 0,
    working_directory   TEXT,
    exit_code           INT,
    failure_reason      TEXT,
    scheduler_name      VARCHAR(100),
    runner_host         VARCHAR(200),
    seashells_session_url TEXT
);

CREATE INDEX ix_jobs_public_id   ON jobs (public_id);
CREATE INDEX ix_jobs_user_id     ON jobs (user_id);
CREATE INDEX ix_jobs_tool_id     ON jobs (tool_id);
CREATE INDEX ix_jobs_status      ON jobs (status);
CREATE INDEX ix_jobs_created_at  ON jobs (created_at);

-- ── Job inputs ─────────────────────────────────────────────────────────────

CREATE TABLE job_inputs (
    id                          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id                      UUID        NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    input_json                  JSONB,
    normalized_cli_args_json    JSONB,
    uploaded_input_manifest_json JSONB,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_job_inputs_job_id ON job_inputs (job_id);

-- ── Job events ─────────────────────────────────────────────────────────────

CREATE TABLE job_events (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id       UUID        NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    level        VARCHAR(10) NOT NULL
                     CHECK (level IN ('debug', 'info', 'warn', 'error')),
    event_type   VARCHAR(50),
    message      TEXT,
    payload_json JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_job_events_job_id     ON job_events (job_id);
CREATE INDEX ix_job_events_created_at ON job_events (created_at);

-- ── Job logs ───────────────────────────────────────────────────────────────

CREATE TABLE job_logs (
    id           UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id       UUID        NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    stream_type  VARCHAR(10) NOT NULL
                     CHECK (stream_type IN ('stdout', 'stderr', 'system')),
    chunk_index  INT         NOT NULL,
    content      TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_job_logs_job_id     ON job_logs (job_id);
CREATE INDEX ix_job_logs_created_at ON job_logs (created_at);

-- ── Job results ────────────────────────────────────────────────────────────

CREATE TABLE job_results (
    id                      UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id                  UUID    NOT NULL UNIQUE REFERENCES jobs(id) ON DELETE CASCADE,
    summary_json            JSONB,
    metrics_json            JSONB,
    result_json             JSONB,
    completed_successfully  BOOLEAN,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_job_results_job_id ON job_results (job_id);

-- ── Artifacts ──────────────────────────────────────────────────────────────

CREATE TABLE artifacts (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    job_id          UUID         NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    category        VARCHAR(50),
    logical_name    VARCHAR(200),
    storage_backend VARCHAR(20)  NOT NULL DEFAULT 'local',
    storage_key     TEXT,
    file_name       VARCHAR(500),
    mime_type       VARCHAR(100),
    size_bytes      BIGINT,
    sha256          VARCHAR(64),
    is_primary      BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX ix_artifacts_job_id     ON artifacts (job_id);
CREATE INDEX ix_artifacts_created_at ON artifacts (created_at);

-- ── App settings ───────────────────────────────────────────────────────────

CREATE TABLE app_settings (
    id         UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    key        VARCHAR(100) NOT NULL UNIQUE,
    value_json JSONB,
    updated_at TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX ix_app_settings_key ON app_settings (key);

-- ── User preferences ───────────────────────────────────────────────────────

CREATE TABLE user_preferences (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id           UUID        NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    theme             VARCHAR(10) NOT NULL DEFAULT 'system'
                          CHECK (theme IN ('light', 'dark', 'system')),
    accent_color      VARCHAR(20) NOT NULL DEFAULT 'turquoise',
    particles_enabled BOOLEAN     NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_user_preferences_user_id ON user_preferences (user_id);
