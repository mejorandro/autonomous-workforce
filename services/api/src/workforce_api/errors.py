"""Application-wide error responses."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.errors import UndefinedColumn, UndefinedTable
from sqlalchemy.exc import OperationalError, ProgrammingError


def _invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Leave out the rejected input: it may contain a credential, such as a token in a URL."""
    detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


def _database_unavailable(_: Request, __: OperationalError) -> JSONResponse:
    return JSONResponse({"detail": "The database is unavailable"}, status_code=503)


def _schema_outdated(_: Request, error: ProgrammingError) -> JSONResponse:
    if not isinstance(error.orig, UndefinedTable | UndefinedColumn):
        raise error
    detail = "The database schema is out of date. Run: uv run alembic upgrade head"
    return JSONResponse({"detail": detail}, status_code=503)


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(OperationalError, _database_unavailable)
    app.add_exception_handler(ProgrammingError, _schema_outdated)
