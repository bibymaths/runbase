"""Tool Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import InstallMode

# A language label: lower case, digits and + . _ -, up to 20 characters.
RUNTIME_PATTERN = r"^[a-z][a-z0-9+._-]{0,19}$"

# What env-script can run the entrypoint with (#62).
Interpreter = Literal["python", "Rscript", "julia"]


class ToolRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str = Field(..., description="Internal UUID of the tool.")
    slug: str = Field(..., description="URL-safe unique identifier, e.g. 'blastn-2.14'.")
    name: str = Field(..., description="Human-readable display name.")
    description: str | None = Field(None, description="Optional long description.")
    runtime_type: str = Field(..., description="The tool's language, e.g. python, rust, java.")
    install_mode: str = Field(
        ..., description="How the tool is installed: 'pypi', 'submodule', 'binary'."
    )
    source_reference: str | None = Field(
        None, description="Git URL or package spec used for installation."
    )
    package_name: str | None = Field(None, description="PyPI package name or binary package name.")
    executable_path: str | None = Field(None, description="Absolute path to the compiled binary.")
    interpreter: str | None = Field(
        None,
        description="env-script: the program that runs the entrypoint (python, Rscript, julia).",
    )
    entrypoint: str | None = Field(
        None, description="Python dotted module path (e.g. 'mymod.cli:main')."
    )
    version: str | None = Field(
        None, description="Semver string for the currently installed version."
    )
    default_command_template: str | None = Field(None, description="Jinja2 CLI template string.")
    input_schema_json: dict[str, Any] | None = Field(
        None, description="JSON Schema for accepted inputs."
    )
    output_schema_json: dict[str, Any] | None = Field(
        None, description="JSON Schema for produced outputs."
    )
    artifact_rules_json: dict[str, Any] | None = Field(
        None, description="Glob rules for artifact collection."
    )
    resource_defaults_json: dict[str, Any] | None = Field(
        None, description="Default CPU/memory resource hints."
    )
    is_active: bool = Field(True, description="Whether new jobs can be submitted for this tool.")
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ToolSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    description: str | None = None
    runtime_type: str
    install_mode: str | None = None
    version: str | None = None
    is_active: bool = True


class ToolCreate(BaseModel):
    """Payload to register a new tool."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "slug": "blastn-2.14",
                "name": "BLAST+ nucleotide search",
                "description": "NCBI BLAST+ local alignment search tool (nucleotide-nucleotide).",
                "runtime_type": "cpp",
                "install_mode": "binary",
                "version": "2.14.0",
                "executable_path": "/usr/bin/blastn",
                "artifact_rules_json": {"patterns": ["*.xml", "*.tsv"]},
                "resource_defaults_json": {"cpu": 4, "memory_mb": 2048},
            }
        }
    )

    slug: str = Field(
        ...,
        min_length=1,
        max_length=120,
        pattern=r"^[a-z0-9](?:[a-z0-9.\-]*[a-z0-9])?$",
        description=(
            "URL-safe slug: lowercase alphanumeric with optional hyphens and dots "
            "(must start and end with a letter or digit, e.g. 'blastn-2.14')."
        ),
    )
    name: str = Field(..., min_length=1, max_length=200, description="Human-readable display name.")
    description: str | None = Field(None, description="Optional long description.")
    runtime_type: str = Field(
        ...,
        pattern=RUNTIME_PATTERN,
        description=(
            "The tool's language, a lower-case label: python, cpp, rust, go, java, r, julia, "
            "shell, ... (python and cpp have runners of their own; any language can use the "
            "executable install mode)."
        ),
    )
    install_mode: InstallMode = Field(..., description="Installation mode.")
    source_reference: str | None = None
    package_name: str | None = None
    executable_path: str | None = None
    interpreter: Interpreter | None = Field(
        None,
        description=(
            "env-script: the program that runs the entrypoint inside the environment: python "
            "(the default), Rscript or julia. uv projects run python only."
        ),
    )
    entrypoint: str | None = None
    version: str | None = Field(None, max_length=50)
    default_command_template: str | None = None
    input_schema_json: dict[str, Any] | None = None
    output_schema_json: dict[str, Any] | None = None
    artifact_rules_json: dict[str, Any] | None = None
    resource_defaults_json: dict[str, Any] | None = None


class ToolUpdate(BaseModel):
    """Partial update payload for an existing tool."""

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    version: str | None = Field(None, max_length=50)
    default_command_template: str | None = None
    input_schema_json: dict[str, Any] | None = None
    output_schema_json: dict[str, Any] | None = None
    is_active: bool | None = None


class ToolVersionCreate(BaseModel):
    """Payload to register a new version for an existing tool."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "version_label": "2.15.0",
                "command_template": "blastn -query {input} -db {db} -out {output}",
                "compatibility_notes": "Requires BLAST+ >= 2.15",
            }
        }
    )

    version_label: str = Field(
        ..., min_length=1, max_length=50, description="Semver or named label."
    )
    install_manifest_json: dict[str, Any] | None = Field(
        None, description="Install steps or checksums."
    )
    command_template: str | None = Field(None, description="Version-specific CLI template.")
    compatibility_notes: str | None = Field(
        None, description="Free-text compatibility information."
    )


class ToolVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool_id: str
    version_label: str
    install_manifest_json: dict[str, Any] | None = None
    command_template: str | None = None
    compatibility_notes: str | None = None
    created_at: datetime | None = None


# Literal type used only in delete response
ToolDeletedOk = Literal["deleted"]
