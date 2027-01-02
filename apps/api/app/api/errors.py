from typing import Any

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException

from app.core.errors import DomainError, RateLimitedError

log = structlog.get_logger()
STATUS = {
    "not_found": 404,
    "not_signed_in": 401,
    "forbidden_origin": 403,
    "invalid_input": 422,
    "conflict": 409,
    "account_link_required": 409,
    "duplicate": 409,
    "limit_reached": 409,
    "version_conflict": 409,
    "proposal_closed": 409,
    "run_active": 409,
    "rate_limited": 429,
    "ai_allowance": 429,
    "no_answer": 502,
    "ai_answer": 502,
    "unavailable": 503,
    "ai_unavailable": 503,
    "ai_limit": 503,
}


def error_response(
    request: Request, status: int, code: str, message: str, fields: dict[str, str] | None = None
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "")
    body = {"error": {"code": code, "message": message, "fields": fields or {}, "request_id": request_id}}
    return JSONResponse(body, status_code=status)


def field_name(place: tuple[int | str, ...], body: Any) -> str:
    """The field that an error is about, as the browser sent it."""
    # In a body that can have several shapes, the place starts with the name of the shape.
    if place and isinstance(body, dict) and place[0] in (body.get("agent"), body.get("kind")):
        place = place[1:]
    return ".".join(str(part) for part in place) or "body"


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain(request: Request, error: DomainError) -> JSONResponse:
        response = error_response(request, STATUS.get(error.code, 400), error.code, error.message, error.fields)
        if isinstance(error, RateLimitedError):
            response.headers["Retry-After"] = str(error.retry_after)
        return response

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeoutError)
    async def database(request: Request, error: Exception) -> JSONResponse:
        """The free database sleeps, so a failed connection means "try again", not "broken"."""
        log.warning("database_unavailable", error_type=type(error).__name__)
        return error_response(
            request, 503, "unavailable", "The database is not answering yet. Please try again in a moment."
        )

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = {field_name(e["loc"][1:], error.body): e["msg"].removeprefix("Value error, ") for e in error.errors()}
        return error_response(request, 422, "invalid_input", "Some fields need attention.", fields)

    @app.exception_handler(HTTPException)
    async def http(request: Request, error: HTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed", 413: "too_large"}.get(error.status_code, "http_error")
        return error_response(request, error.status_code, code, str(error.detail))
