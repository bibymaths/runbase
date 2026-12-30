"""JSON Schema checks: a tool's input schema, and a job's inputs against it (#48)."""

from __future__ import annotations

from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from jsonschema.validators import validator_for

from app.core.errors import DomainValidationError


def _path(parts) -> str:
    return ".".join(str(p) for p in parts)


def check_schema(schema: dict[str, Any] | None, field: str = "input_schema_json") -> None:
    """422 unless ``schema`` is a valid JSON Schema (its own $schema, or 2020-12)."""
    if schema is None:
        return
    cls = validator_for(schema, default=Draft202012Validator)
    try:
        cls.check_schema(schema)
    except SchemaError as exc:
        raise DomainValidationError(
            f"{field} is not a valid JSON Schema.",
            errors=[{"path": _path([field, *exc.path]), "message": exc.message}],
        ) from None


def validate_inputs(schema: dict[str, Any] | None, inputs: dict[str, Any] | None) -> None:
    """422 listing every way ``inputs`` breaks ``schema``; no schema accepts anything."""
    if schema is None:
        return
    cls = validator_for(schema, default=Draft202012Validator)
    errors = sorted(cls(schema).iter_errors(inputs or {}), key=lambda e: list(map(str, e.path)))
    if errors:
        raise DomainValidationError(
            f"The inputs do not match the tool's input schema ({len(errors)} problem(s)).",
            errors=[{"path": _path(e.path), "message": e.message} for e in errors],
        )
