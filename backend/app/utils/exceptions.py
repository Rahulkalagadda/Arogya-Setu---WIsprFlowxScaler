"""
Centralized domain exceptions and global FastAPI exception handlers.

Every error response uses a consistent JSON envelope while keeping ``detail``
for compatibility with FastAPI defaults and existing frontend error handlers:
{
    "status": "error",
    "error_code": "CONFLICT",
    "message": "User with this email already exists.",
    "detail": "User with this email already exists.",
    "request_id": "..."
}
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("arogya_setu.errors")

_STATUS_CODE_NAMES: dict[int, str] = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
    500: "INTERNAL_SERVER_ERROR",
    502: "BAD_GATEWAY",
    503: "SERVICE_UNAVAILABLE",
    504: "GATEWAY_TIMEOUT",
}


class AppException(Exception):
    """Base domain exception mapped deterministically to an HTTP status code."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: Optional[str] = None,
        details: Optional[Any] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code or _STATUS_CODE_NAMES.get(status_code, "ERROR")
        self.details = details


class BadRequestError(AppException):
    def __init__(self, message: str = "Invalid request.", error_code: str = "BAD_REQUEST", details: Any = None) -> None:
        super().__init__(message=message, status_code=400, error_code=error_code, details=details)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Authentication failed.", error_code: str = "UNAUTHORIZED") -> None:
        super().__init__(message=message, status_code=401, error_code=error_code)


class ForbiddenError(AppException):
    def __init__(self, message: str = "Access denied.", error_code: str = "FORBIDDEN") -> None:
        super().__init__(message=message, status_code=403, error_code=error_code)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found.", error_code: str = "NOT_FOUND") -> None:
        super().__init__(message=message, status_code=404, error_code=error_code)


class ConflictError(AppException):
    def __init__(self, message: str = "Resource conflict.", error_code: str = "CONFLICT") -> None:
        super().__init__(message=message, status_code=409, error_code=error_code)


class ExternalServiceError(AppException):
    def __init__(self, message: str = "Upstream provider error.", error_code: str = "BAD_GATEWAY") -> None:
        super().__init__(message=message, status_code=502, error_code=error_code)


class ServiceUnavailableError(AppException):
    def __init__(self, message: str = "Service temporarily unavailable.", error_code: str = "SERVICE_UNAVAILABLE") -> None:
        super().__init__(message=message, status_code=503, error_code=error_code)


def _get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", None) or request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]


def _error_response(
    request: Request,
    status_code: int,
    error_code: str,
    message: str,
    details: Any = None,
) -> JSONResponse:
    req_id = _get_request_id(request)
    payload: dict[str, Any] = {
        "status": "error",
        "error_code": error_code,
        "message": message,
        "detail": message,
        "request_id": req_id,
    }
    if details is not None:
        payload["errors"] = details
    return JSONResponse(
        status_code=status_code,
        content=payload,
        headers={"X-Request-ID": req_id},
    )


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Attaches a correlation ID to every request and response."""

    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", req_id)
        return response


def register_exception_handlers(app: FastAPI) -> None:
    """Register global handlers for domain, HTTP, validation, DB, and unexpected errors."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        return _error_response(request, exc.status_code, exc.error_code, exc.message, exc.details)

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODE_NAMES.get(exc.status_code, "HTTP_ERROR")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return _error_response(request, exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        formatted = [
            {
                "field": ".".join(str(part) for part in err.get("loc", []) if part != "body"),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        return _error_response(
            request,
            status_code=422,
            error_code="VALIDATION_ERROR",
            message="Request validation failed. Check the provided fields.",
            details=formatted,
        )

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, exc: IntegrityError) -> JSONResponse:
        logger.warning("Database integrity conflict [%s]: %s", _get_request_id(request), exc.__class__.__name__)
        return _error_response(
            request,
            status_code=409,
            error_code="CONFLICT",
            message="A record with conflicting unique values already exists.",
        )

    @app.exception_handler(OperationalError)
    async def operational_error_handler(request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("Database unavailable [%s]: %s", _get_request_id(request), exc.__class__.__name__)
        return _error_response(
            request,
            status_code=503,
            error_code="DATABASE_UNAVAILABLE",
            message="Database is temporarily unavailable. Please retry shortly.",
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_error_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        logger.error("Database error [%s]: %s", _get_request_id(request), exc.__class__.__name__)
        return _error_response(
            request,
            status_code=500,
            error_code="DATABASE_ERROR",
            message="A database error occurred while processing the request.",
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        req_id = _get_request_id(request)
        logger.exception("Unhandled exception [%s]", req_id)
        return _error_response(
            request,
            status_code=500,
            error_code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred. Reference the request_id when reporting.",
        )
