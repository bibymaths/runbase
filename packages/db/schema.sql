-- GENERATED FILE: do not edit.
--
-- The PostgreSQL schema produced by the Alembic migrations in
-- apps/api/alembic/versions.  Regenerate with:
--     python apps/api/scripts/dump_schema.py
-- Build a database with:  cd apps/api && python -m app.db.migrate

BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_baseline

CREATE TABLE users (
    id VARCHAR(36) NOT NULL,
    email VARCHAR(320) NOT NULL,
    hashed_password VARCHAR NOT NULL,
    display_name VARCHAR(200),
    role VARCHAR(10) DEFAULT 'user' NOT NULL,
    is_active BOOLEAN DEFAULT '1' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT ck_users_role CHECK (role IN ('admin', 'user', 'viewer')),
    UNIQUE (email)
);

CREATE INDEX ix_users_email ON users (email);

CREATE INDEX ix_users_created_at ON users (created_at);

CREATE TABLE tools (
    id VARCHAR(36) NOT NULL,
    slug VARCHAR(120) NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    runtime_type VARCHAR(20) NOT NULL,
    install_mode VARCHAR(20) NOT NULL,
    source_reference TEXT,
    package_name VARCHAR(200),
    executable_path TEXT,
    entrypoint TEXT,
    version VARCHAR(50),
    default_command_template TEXT,
    input_schema_json JSONB,
    output_schema_json JSONB,
    artifact_rules_json JSONB,
    resource_defaults_json JSONB,
    is_active BOOLEAN DEFAULT '1' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT ck_tools_runtime_type CHECK (runtime_type IN ('python', 'cpp')),
    CONSTRAINT ck_tools_install_mode CHECK (install_mode IN ('submodule', 'pypi', 'binary')),
    UNIQUE (slug)
);

CREATE INDEX ix_tools_slug ON tools (slug);

CREATE INDEX ix_tools_created_at ON tools (created_at);

CREATE TABLE tool_versions (
    id VARCHAR(36) NOT NULL,
    tool_id VARCHAR(36) NOT NULL,
    version_label VARCHAR(50) NOT NULL,
    install_manifest_json JSONB,
    command_template TEXT,
    compatibility_notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(tool_id) REFERENCES tools (id) ON DELETE CASCADE
);

CREATE INDEX ix_tool_versions_tool_id ON tool_versions (tool_id);

CREATE INDEX ix_tool_versions_created_at ON tool_versions (created_at);

CREATE TABLE jobs (
    id VARCHAR(36) NOT NULL,
    public_id VARCHAR(12) NOT NULL,
    user_id VARCHAR(36),
    tool_id VARCHAR(36) NOT NULL,
    tool_version_id VARCHAR(36),
    status VARCHAR(20) DEFAULT 'pending' NOT NULL,
    submit_source VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    queued_at TIMESTAMP WITH TIME ZONE,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    cancelled_at TIMESTAMP WITH TIME ZONE,
    timeout_seconds INTEGER,
    retry_count INTEGER DEFAULT '0' NOT NULL,
    working_directory TEXT,
    exit_code INTEGER,
    failure_reason TEXT,
    scheduler_name VARCHAR(100),
    runner_host VARCHAR(200),
    seashells_session_url TEXT,
    PRIMARY KEY (id),
    CONSTRAINT ck_jobs_status CHECK (status IN ('pending','queued','running','succeeded','failed','cancelled','timed_out')),
    UNIQUE (public_id),
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL,
    FOREIGN KEY(tool_id) REFERENCES tools (id) ON DELETE RESTRICT,
    FOREIGN KEY(tool_version_id) REFERENCES tool_versions (id) ON DELETE SET NULL
);

CREATE INDEX ix_jobs_public_id ON jobs (public_id);

CREATE INDEX ix_jobs_user_id ON jobs (user_id);

CREATE INDEX ix_jobs_tool_id ON jobs (tool_id);

CREATE INDEX ix_jobs_status ON jobs (status);

CREATE INDEX ix_jobs_created_at ON jobs (created_at);

CREATE TABLE job_inputs (
    id VARCHAR(36) NOT NULL,
    job_id VARCHAR(36) NOT NULL,
    input_json JSONB,
    normalized_cli_args_json JSONB,
    uploaded_input_manifest_json JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_inputs_job_id ON job_inputs (job_id);

CREATE TABLE job_events (
    id VARCHAR(36) NOT NULL,
    job_id VARCHAR(36) NOT NULL,
    level VARCHAR(10) NOT NULL,
    event_type VARCHAR(50),
    message TEXT,
    payload_json JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT ck_job_events_level CHECK (level IN ('debug', 'info', 'warn', 'error')),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_events_job_id ON job_events (job_id);

CREATE INDEX ix_job_events_created_at ON job_events (created_at);

CREATE TABLE job_logs (
    id VARCHAR(36) NOT NULL,
    job_id VARCHAR(36) NOT NULL,
    stream_type VARCHAR(10) NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT ck_job_logs_stream_type CHECK (stream_type IN ('stdout', 'stderr', 'system')),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_logs_job_id ON job_logs (job_id);

CREATE INDEX ix_job_logs_created_at ON job_logs (created_at);

CREATE TABLE job_results (
    id VARCHAR(36) NOT NULL,
    job_id VARCHAR(36) NOT NULL,
    summary_json JSONB,
    metrics_json JSONB,
    result_json JSONB,
    completed_successfully BOOLEAN,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    UNIQUE (job_id),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_results_job_id ON job_results (job_id);

CREATE TABLE artifacts (
    id VARCHAR(36) NOT NULL,
    job_id VARCHAR(36) NOT NULL,
    category VARCHAR(50),
    logical_name VARCHAR(200),
    storage_backend VARCHAR(20) DEFAULT 'local' NOT NULL,
    storage_key TEXT,
    file_name VARCHAR(500),
    mime_type VARCHAR(100),
    size_bytes BIGINT,
    sha256 VARCHAR(64),
    is_primary BOOLEAN DEFAULT '0' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_artifacts_job_id ON artifacts (job_id);

CREATE INDEX ix_artifacts_created_at ON artifacts (created_at);

CREATE TABLE app_settings (
    id VARCHAR(36) NOT NULL,
    key VARCHAR(100) NOT NULL,
    value_json JSONB,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    UNIQUE (key)
);

CREATE INDEX ix_app_settings_key ON app_settings (key);

CREATE TABLE user_preferences (
    id VARCHAR(36) NOT NULL,
    user_id VARCHAR(36) NOT NULL,
    theme VARCHAR(10) DEFAULT 'system' NOT NULL,
    accent_color VARCHAR(20) DEFAULT 'turquoise' NOT NULL,
    particles_enabled BOOLEAN DEFAULT '1' NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    CONSTRAINT ck_user_preferences_theme CHECK (theme IN ('light', 'dark', 'system')),
    UNIQUE (user_id),
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_user_preferences_user_id ON user_preferences (user_id);

INSERT INTO alembic_version (version_num) VALUES ('0001_baseline') RETURNING alembic_version.version_num;

-- Running upgrade 0001_baseline -> 0002_audit_log

CREATE TABLE audit_logs (
    id VARCHAR(36) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    user_email VARCHAR(320) NOT NULL,
    user_role VARCHAR(10) NOT NULL,
    action VARCHAR(50) NOT NULL,
    entity_type VARCHAR(50),
    entity_id VARCHAR(200),
    detail_json JSONB,
    PRIMARY KEY (id)
);

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE INDEX ix_audit_logs_user_email ON audit_logs (user_email);

CREATE INDEX ix_audit_logs_action ON audit_logs (action);

UPDATE alembic_version SET version_num='0002_audit_log' WHERE alembic_version.version_num = '0001_baseline';

-- Running upgrade 0002_audit_log -> 0003_scheduler_job_id

ALTER TABLE jobs ADD COLUMN scheduler_job_id VARCHAR(100);

UPDATE alembic_version SET version_num='0003_scheduler_job_id' WHERE alembic_version.version_num = '0002_audit_log';

-- Running upgrade 0003_scheduler_job_id -> 0004_env_script_install_mode

ALTER TABLE tools DROP CONSTRAINT ck_tools_install_mode;

ALTER TABLE tools ADD CONSTRAINT ck_tools_install_mode CHECK (install_mode IN ('submodule', 'pypi', 'binary', 'env-script'));

UPDATE alembic_version SET version_num='0004_env_script_install_mode' WHERE alembic_version.version_num = '0003_scheduler_job_id';

-- Running upgrade 0004_env_script_install_mode -> 0005_sweeps

CREATE TABLE sweeps (
    id VARCHAR(36) NOT NULL,
    public_id VARCHAR(12) NOT NULL,
    name VARCHAR(200),
    tool_id VARCHAR(36) NOT NULL,
    user_id VARCHAR(36),
    spec_json JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    PRIMARY KEY (id),
    UNIQUE (public_id),
    FOREIGN KEY(tool_id) REFERENCES tools (id) ON DELETE RESTRICT,
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_sweeps_tool_id ON sweeps (tool_id);

CREATE INDEX ix_sweeps_user_id ON sweeps (user_id);

CREATE INDEX ix_sweeps_created_at ON sweeps (created_at);

ALTER TABLE jobs ADD COLUMN sweep_id VARCHAR(36);

ALTER TABLE jobs ADD CONSTRAINT fk_jobs_sweep_id_sweeps FOREIGN KEY(sweep_id) REFERENCES sweeps (id) ON DELETE SET NULL;

CREATE INDEX ix_jobs_sweep_id ON jobs (sweep_id);

UPDATE alembic_version SET version_num='0005_sweeps' WHERE alembic_version.version_num = '0004_env_script_install_mode';

-- Running upgrade 0005_sweeps -> 0006_job_dependencies

CREATE TABLE job_dependencies (
    job_id VARCHAR(36) NOT NULL,
    depends_on_id VARCHAR(36) NOT NULL,
    alias VARCHAR(120) NOT NULL,
    PRIMARY KEY (job_id, depends_on_id),
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE,
    FOREIGN KEY(depends_on_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_job_dependencies_depends_on_id ON job_dependencies (depends_on_id);

UPDATE alembic_version SET version_num='0006_job_dependencies' WHERE alembic_version.version_num = '0005_sweeps';

-- Running upgrade 0006_job_dependencies -> 0007_generic_runtimes

ALTER TABLE tools DROP CONSTRAINT ck_tools_runtime_type;

ALTER TABLE tools DROP CONSTRAINT ck_tools_install_mode;

ALTER TABLE tools ADD CONSTRAINT ck_tools_install_mode CHECK (install_mode IN ('submodule', 'pypi', 'binary', 'env-script', 'executable'));

UPDATE alembic_version SET version_num='0007_generic_runtimes' WHERE alembic_version.version_num = '0006_job_dependencies';

-- Running upgrade 0007_generic_runtimes -> 0008_tool_interpreter

ALTER TABLE tools ADD COLUMN interpreter VARCHAR(40);

UPDATE alembic_version SET version_num='0008_tool_interpreter' WHERE alembic_version.version_num = '0007_generic_runtimes';

-- Running upgrade 0008_tool_interpreter -> 0009_install_mode_unchecked

ALTER TABLE tools DROP CONSTRAINT ck_tools_install_mode;

UPDATE alembic_version SET version_num='0009_install_mode_unchecked' WHERE alembic_version.version_num = '0008_tool_interpreter';

COMMIT;
