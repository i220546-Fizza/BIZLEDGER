"""One error shape for the whole API: {"error": {code, message, request_id, details?}}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from starlette.exceptions import HTTPException

logger = logging.getLogger("bizledger")


class AppError(Exception):
    """An expected failure that is safe to describe to the client."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _response(
    request: Request, status_code: int, code: str, message: str, details: Any = None
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    error: dict[str, Any] = {"code": code, "message": message, "request_id": request_id}
    if details is not None:
        error["details"] = details
    headers = {"X-Request-ID": request_id} if request_id else None
    return JSONResponse({"error": error}, status_code=status_code, headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return _response(request, exc.status_code, exc.code, exc.message)

    @app.exception_handler(HTTPException)
    def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return _response(request, exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Leave out the submitted input: it can hold passwords.
        details = [{"field": e["loc"], "message": e["msg"]} for e in exc.errors()]
        return _response(
            request,
            422,
            "validation_error",
            "Some fields are not valid.",
            jsonable_encoder(details),
        )

    @app.exception_handler(OperationalError)
    def handle_database_error(request: Request, exc: OperationalError) -> JSONResponse:
        logger.error("Database operation failed", exc_info=exc)
        return _response(
            request, 503, "database_unavailable", "The database is not reachable right now."
        )

    @app.exception_handler(IntegrityError)
    def handle_conflict(request: Request, exc: IntegrityError) -> JSONResponse:
        # Services check first; this is for two requests racing each other.
        logger.warning("Integrity error: %s", type(exc.orig).__name__)
        return _response(
            request, 409, "conflict", "Someone else just saved the same thing. Reload the page."
        )

    @app.exception_handler(Exception)
    def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error", exc_info=exc)
        return _response(request, 500, "internal_error", "Something went wrong on the server.")
