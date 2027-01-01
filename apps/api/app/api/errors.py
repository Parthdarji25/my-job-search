import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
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
    "rate_limited": 429,
    "unavailable": 503,
}


def error_response(
    request: Request, status: int, code: str, message: str, fields: dict[str, str] | None = None
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "")
    body = {"error": {"code": code, "message": message, "fields": fields or {}, "request_id": request_id}}
    return JSONResponse(body, status_code=status)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain(request: Request, error: DomainError) -> JSONResponse:
        response = error_response(request, STATUS.get(error.code, 400), error.code, error.message, error.fields)
        if isinstance(error, RateLimitedError):
            response.headers["Retry-After"] = str(error.retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, error: RequestValidationError) -> JSONResponse:
        fields = {
            ".".join(str(p) for p in e["loc"][1:]) or "body": e["msg"].removeprefix("Value error, ")
            for e in error.errors()
        }
        return error_response(request, 422, "invalid_input", "Some fields need attention.", fields)

    @app.exception_handler(HTTPException)
    async def http(request: Request, error: HTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(error.status_code, "http_error")
        return error_response(request, error.status_code, code, str(error.detail))

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        log.error("unhandled_error", path=request.url.path, error_type=type(error).__name__)
        return error_response(request, 500, "internal", "Something went wrong on our side. Please try again.")
