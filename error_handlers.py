import logging
import uuid

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

STATUS_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    429: "RATE_LIMITED",
}


# Postgres errors that are the client's fault; anything else is a server problem
DB_CLIENT_ERRORS = {
    "22P02": (400, "BAD_REQUEST", "Invalid identifier format."),
    "23503": (400, "BAD_REQUEST", "Referenced resource does not exist."),
    "23505": (409, "CONFLICT", "Resource already exists."),
}


# A missing table, column or function: the database lacks a migration the API needs
SCHEMA_MISMATCH_STATES = {"42P01", "42703", "42883"}


class ApiError(Exception):
    """An error with a stable code, e.g. ApiError(400, "SPLIT_SUM_MISMATCH", "...")."""

    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def error_response(
    status_code: int, code: str, message: str, headers: dict | None = None, **extra
) -> JSONResponse:
    """Build the spec error shape: {"error": {"code": ..., "message": ...}}."""
    body = {"error": {"code": code, "message": message, **extra}}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


def _validation_message(error: RequestValidationError) -> str:
    first = error.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body")
    return f"{field}: {first['msg']}" if field else first["msg"]


async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
    return error_response(error.status_code, error.code, error.message)


async def http_error_handler(
    request: Request, error: StarletteHTTPException
) -> JSONResponse:
    code = STATUS_CODES.get(error.status_code, "HTTP_ERROR")
    return error_response(
        error.status_code, code, str(error.detail), headers=error.headers
    )


async def validation_error_handler(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    return error_response(422, "VALIDATION_ERROR", _validation_message(error))


async def database_error_handler(
    request: Request, error: psycopg.Error
) -> JSONResponse:
    if error.sqlstate in DB_CLIENT_ERRORS:
        status_code, code, message = DB_CLIENT_ERRORS[error.sqlstate]
        return error_response(status_code, code, message)
    error_id = str(uuid.uuid4())
    if error.sqlstate in SCHEMA_MISMATCH_STATES:
        logger.error(
            "Schema mismatch [%s] on %s %s: %s",
            error_id,
            request.method,
            request.url.path,
            error,
        )
        return error_response(
            500,
            "SCHEMA_MISMATCH",
            "The database is out of date. Apply the latest migrations.",
            error_id=error_id,
        )
    logger.error(
        "Database error [%s] on %s %s: sqlstate=%s message=%s",
        error_id,
        request.method,
        request.url.path,
        error.sqlstate,
        error,
    )
    return error_response(
        500, "DATABASE_ERROR", "A database error occurred.", error_id=error_id
    )


async def unexpected_error_handler(request: Request, error: Exception) -> JSONResponse:
    # Details go to the logs only; error_id lets a reported error be found there
    error_id = str(uuid.uuid4())
    logger.exception(
        "Unhandled error [%s] on %s %s", error_id, request.method, request.url.path
    )
    return error_response(
        500, "INTERNAL_ERROR", "Something went wrong. Try again.", error_id=error_id
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(psycopg.Error, database_error_handler)
    app.add_exception_handler(Exception, unexpected_error_handler)
