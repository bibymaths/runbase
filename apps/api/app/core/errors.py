"""Centralized error handling — custom exception types and FastAPI exception handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AlgoCellError(Exception):
    """Base exception for all application-specific errors."""

    status_code: int = 500
    detail: str = "An unexpected error occurred."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.__class__.detail
        super().__init__(self.detail)


class NotFoundError(AlgoCellError):
    status_code = 404
    detail = "Resource not found."


class DomainValidationError(AlgoCellError):
    status_code = 422
    detail = "Validation failed."


class ConflictError(AlgoCellError):
    status_code = 409
    detail = "Conflict with existing resource."


class StorageError(AlgoCellError):
    status_code = 500
    detail = "Storage operation failed."


class ServiceUnavailableError(AlgoCellError):
    status_code = 503
    detail = "Service temporarily unavailable."


def _algocell_error_handler(request: Request, exc: AlgoCellError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all custom exception handlers to a FastAPI application instance."""
    app.add_exception_handler(AlgoCellError, _algocell_error_handler)  # type: ignore[arg-type]
