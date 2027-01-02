import re
import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import FastAPI, Request, Response
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.deps import forwarded
from app.api.errors import error_response
from app.core.config import Settings
from app.core.monitoring import report

log = structlog.get_logger()
MAX_BODY_BYTES = 4_000_000
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


class BodyLimit:
    """Stops reading a request at MAX_BODY_BYTES, whatever its headers claim, so one request cannot fill the memory."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        read = 0

        async def limited() -> Message:
            nonlocal read
            message = await receive()
            read += len(message.get("body", b""))
            if read > MAX_BODY_BYTES:
                raise HTTPException(413, "This request is too large. Send a smaller file.")
            return message

        await self.app(scope, limited, send)


def route_of(request: Request) -> str:
    """The pattern of the address after /api, such as /applications/{application_id}, never the address itself."""
    return getattr(request.scope.get("route"), "path", "unmatched")


def install_middleware(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        given = request.headers.get("x-request-id", "")
        request_id = given if re.fullmatch(r"[A-Za-z0-9-]{8,64}", given) else uuid.uuid4().hex
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        # region: own-site
        if request.method not in SAFE_METHODS and request.headers.get("origin") != settings.web_origin:
            response: Response = error_response(
                request, 403, "forbidden_origin", f"This request did not come from the {settings.app_name} website."
            )
        # endregion: own-site
        else:
            try:
                response = await call_next(request)
            except Exception as error:
                report("unhandled_error", error, method=request.method, route=route_of(request))
                response = error_response(
                    request, 500, "internal", "Something went wrong on our side. Please try again."
                )
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["X-Request-ID"] = request_id
        log.info(
            "request",
            method=request.method,
            route=route_of(request),
            status=response.status_code,
            ms=round((time.perf_counter() - started) * 1000),
            # Only how many, for the setting TRUSTED_PROXY_HOPS. An address would be personal data.
            forwarded=len(forwarded(request)),
        )
        return response
