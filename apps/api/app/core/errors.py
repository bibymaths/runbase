"""Centralized error handling — custom exception types and FastAPI exception handlers."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base exception for all application-specific errors."""

    status_code: int = 500
    code: str = "internal_error"
    detail: str = "An unexpected error occurred."

    def __init__(self, detail: str | None = None, errors: list[dict] | None = None) -> None:
        self.detail = detail or self.__class__.detail
        # Optional details, e.g. each failed check of a JSON Schema.
        self.errors = errors
        super().__init__(self.detail)


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"
    detail = "Resource not found."


class DomainValidationError(AppError):
    status_code = 422
    code = "validation_error"
    detail = "Validation failed."


class ConflictError(AppError):
    status_code = 409
    code = "conflict"
    detail = "Conflict with existing resource."


class StorageError(AppError):
    status_code = 500
    code = "storage_error"
    detail = "Storage operation failed."


class ServiceUnavailableError(AppError):
    status_code = 503
    code = "service_unavailable"
    detail = "Service temporarily unavailable."


class AuthenticationError(AppError):
    status_code = 401
    code = "authentication_error"
    detail = "Authentication required."


class AuthorizationError(AppError):
    status_code = 403
    code = "authorization_error"
    detail = "Insufficient permissions."


def _app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "detail": exc.detail}
        | ({"errors": exc.errors} if exc.errors else {}),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all custom exception handlers to a FastAPI application instance."""
    app.add_exception_handler(AppError, _app_error_handler)  # type: ignore[arg-type]
