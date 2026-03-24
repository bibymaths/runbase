"""Centralized error handling — custom exception types and FastAPI exception handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

# ---------------------------------------------------------------------------
# Custom exception hierarchy
# ---------------------------------------------------------------------------


class BioplatError(Exception):
    """Base exception for all application-specific errors."""

    status_code: int = 500
    detail: str = "An unexpected error occurred."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.__class__.detail
        super().__init__(self.detail)


class NotFoundError(BioplatError):
    """Raised when a requested resource does not exist."""

    status_code = 404
    detail = "Resource not found."


class DomainValidationError(BioplatError):
    """Raised when input data fails domain-level validation.

    Named ``DomainValidationError`` (not ``ValidationError``) to avoid
    shadowing Pydantic's ``ValidationError`` and FastAPI's
    ``RequestValidationError``, which are both imported throughout the stack.
    """

    status_code = 422
    detail = "Validation failed."


class ConflictError(BioplatError):
    """Raised when a write operation conflicts with existing data (e.g. duplicate key)."""

    status_code = 409
    detail = "Conflict with existing resource."


class StorageError(BioplatError):
    """Raised when a file storage operation fails."""

    status_code = 500
    detail = "Storage operation failed."


class ServiceUnavailableError(BioplatError):
    """Raised when an external or downstream dependency is unreachable."""

    status_code = 503
    detail = "Service temporarily unavailable."


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


def _bioplat_error_handler(request: Request, exc: BioplatError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all custom exception handlers to a FastAPI application instance."""
    app.add_exception_handler(BioplatError, _bioplat_error_handler)  # type: ignore[arg-type]
