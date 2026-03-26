"""Tool Pydantic schemas."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class ToolRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    description: str | None = None
    runtime_type: str
    install_mode: str
    source_reference: str | None = None
    package_name: str | None = None
    executable_path: str | None = None
    entrypoint: str | None = None
    version: str | None = None
    default_command_template: str | None = None
    input_schema_json: dict[str, Any] | None = None
    output_schema_json: dict[str, Any] | None = None
    artifact_rules_json: dict[str, Any] | None = None
    resource_defaults_json: dict[str, Any] | None = None
    is_active: bool = True
    created_at: str | None = None
    updated_at: str | None = None


class ToolSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    description: str | None = None
    runtime_type: str
    version: str | None = None
    is_active: bool = True


class ToolCreate(BaseModel):
    slug: str
    name: str
    description: str | None = None
    runtime_type: str
    install_mode: str
    source_reference: str | None = None
    package_name: str | None = None
    executable_path: str | None = None
    entrypoint: str | None = None
    version: str | None = None
    default_command_template: str | None = None
    input_schema_json: dict[str, Any] | None = None
    output_schema_json: dict[str, Any] | None = None
    artifact_rules_json: dict[str, Any] | None = None
    resource_defaults_json: dict[str, Any] | None = None


class ToolUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    version: str | None = None
    default_command_template: str | None = None
    input_schema_json: dict[str, Any] | None = None
    output_schema_json: dict[str, Any] | None = None
    is_active: bool | None = None


class ToolVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool_id: str
    version_label: str
    install_manifest_json: dict[str, Any] | None = None
    command_template: str | None = None
    compatibility_notes: str | None = None
    created_at: str | None = None
