"""All configuration through .env (#25).

One example file, infra/.env.example, documents every setting; the API reads
infra/.env and then apps/api/.env (which wins), the web app reads infra/.env.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings, env_files

REPO = Path(__file__).resolve().parents[3]


def _settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


# ── Where settings come from ────────────────────────────────────────────────


def test_api_reads_infra_env_then_its_own(tmp_path, monkeypatch):
    infra_env = tmp_path / "infra.env"
    api_env = tmp_path / "api.env"
    infra_env.write_text("PROJECT_NAME=From Infra\nBATCH_SIZE=3\n")
    api_env.write_text("BATCH_SIZE=7\n")
    for key in ("PROJECT_NAME", "BATCH_SIZE"):
        monkeypatch.delenv(key, raising=False)
    s = Settings(_env_file=(infra_env, api_env))
    assert s.project_name == "From Infra"
    assert s.batch_size == 7


def test_default_env_files_are_infra_then_api(monkeypatch):
    monkeypatch.delenv("ENV_FILE", raising=False)
    files = env_files()
    assert files == (REPO / "infra" / ".env", REPO / "apps" / "api" / ".env")


def test_env_file_variable_overrides_the_list(monkeypatch, tmp_path):
    monkeypatch.setenv("ENV_FILE", str(tmp_path / "x.env"))
    assert env_files() == (tmp_path / "x.env",)
    monkeypatch.setenv("ENV_FILE", "")
    assert env_files() is None


def test_tests_read_no_env_file():
    """conftest.py sets ENV_FILE="": a developer's .env never leaks into the tests."""
    assert env_files() is None


def test_env_example_documents_every_setting():
    example = (REPO / "infra" / ".env.example").read_text()
    keys = {
        line.split("=", 1)[0].lstrip("# ").strip() for line in example.splitlines() if "=" in line
    }
    for name in Settings.model_fields:
        assert name.upper() in keys, name.upper()
    # The web app's own setting.
    assert "NEXT_PUBLIC_API_URL" in keys


def test_env_example_parses_as_settings():
    """The example file, used as it is, gives valid settings."""
    Settings(_env_file=REPO / "infra" / ".env.example")


# ── Values ──────────────────────────────────────────────────────────────────


def test_cors_origins_are_a_comma_separated_list():
    s = _settings(cors_origins=" https://a.org , https://b.org ")
    assert s.cors_origin_list() == ["https://a.org", "https://b.org"]
    assert _settings(cors_origins="").cors_origin_list() == []
    assert _settings().cors_origin_list() == ["http://localhost:3000"]


def test_unknown_accent_is_refused():
    with pytest.raises(ValidationError):
        _settings(accent_color="chartreuse")


@pytest.mark.parametrize("field", ["worker_concurrency", "batch_size", "default_job_timeout"])
def test_counts_must_be_positive(field):
    with pytest.raises(ValidationError):
        _settings(**{field: 0})


def test_default_timeout_cannot_exceed_the_maximum():
    with pytest.raises(ValidationError):
        _settings(default_job_timeout=7200, max_job_timeout=3600)


# ── Production start-up check ───────────────────────────────────────────────


def test_development_needs_nothing():
    assert _settings().production_problems() == []


def test_production_refuses_any_origin():
    problems = _settings(environment="production", cors_origins="*").production_problems()
    assert any("CORS_ORIGINS" in p for p in problems)


def test_production_refuses_localhost_origins():
    problems = _settings(environment="production").production_problems()
    assert any("CORS_ORIGINS" in p for p in problems)


def test_production_with_its_values_is_fine():
    s = _settings(
        environment="production", cors_origins="https://jobs.example.org", jwt_secret="s" * 32
    )
    assert s.production_problems() == []


def test_api_refuses_to_start_in_production_without_its_values(monkeypatch):
    from app.core.config import settings
    from app.main import app

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "cors_origins", "*")
    monkeypatch.setattr(settings, "auto_migrate", False)

    async def _start():
        async with app.router.lifespan_context(app):
            pass

    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        asyncio.run(_start())


# ── The settings are used ───────────────────────────────────────────────────


def test_api_title_and_contact_use_the_settings():
    from app.main import create_app

    app = create_app(_settings(project_name="Acme Jobs", contact_email="ada@acme.example"))
    assert app.title == "Acme Jobs API"
    assert app.contact == {"email": "ada@acme.example"}
    assert create_app(_settings(contact_email="")).contact is None


def test_cors_middleware_follows_the_setting():
    from app.main import create_app

    def has_cors(app):
        return any(m.cls.__name__ == "CORSMiddleware" for m in app.user_middleware)

    assert has_cors(create_app(_settings(cors_origins="https://a.org")))
    assert not has_cors(create_app(_settings(cors_origins="")))


def test_preferences_default_accent_follows_the_setting(client, monkeypatch):
    from app.core.config import settings

    client.delete("/preferences")
    monkeypatch.setattr(settings, "accent_color", "violet")
    assert client.get("/preferences").json()["accent_color"] == "violet"


def test_job_timeout_above_the_maximum_is_refused(client, monkeypatch):
    from app.core.config import settings

    client.post(
        "/tools",
        json={"slug": "cfg-timeout", "name": "T", "runtime_type": "python", "install_mode": "pypi"},
    )
    monkeypatch.setattr(settings, "max_job_timeout", 60)
    r = client.post("/jobs", json={"tool_slug": "cfg-timeout", "timeout_seconds": 120})
    assert r.status_code == 422
    assert "MAX_JOB_TIMEOUT" in r.text


def test_worker_concurrency_is_the_default_for_the_worker(monkeypatch):
    from app.core.config import settings
    from app.workers.__main__ import build_parser

    monkeypatch.setattr(settings, "worker_concurrency", 9)
    monkeypatch.setattr(settings, "worker_poll_interval", 0.5)
    args = build_parser().parse_args([])
    assert args.workers == 9
    assert args.poll_interval == 0.5
