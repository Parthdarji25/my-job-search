"""Crash reports. They say where the code broke, and never what a person wrote."""

import traceback
from pathlib import Path
from typing import Any, cast

import sentry_sdk
import structlog
from sentry_sdk.types import Event, Hint

from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.core.ratelimit import RateLimiter

log = structlog.get_logger()
APP = Path(__file__).resolve().parents[1]
# The free plan takes 5,000 errors a month. The log has every error, so one broken place may report itself less often.
SAME_PLACE_SECONDS = 600
A_DAY = {"python": 100, "javascript": 50}
limiter = RateLimiter()

# region: allowed
EVENT = ("event_id", "timestamp", "level", "platform", "release", "environment", "sdk", "tags")
FRAME = ("filename", "module", "function", "lineno", "colno", "in_app", "pre_context", "context_line", "post_context")


def only_code(event: Event, hint: Hint) -> Event | None:
    """What may leave the server: the kind of error, the places in the code and our own tags.

    This is a list of what is allowed, not of what is removed. A new version of the library can add a field, and that
    field stays here. Messages, variables, addresses, headers and bodies are not on the list.
    """
    given: dict[str, Any] = dict(event)
    errors = [
        {
            "type": error.get("type"),
            "module": error.get("module"),
            "mechanism": {**(error.get("mechanism") or {}), "handled": False},
            "stacktrace": {"frames": [_pick(frame, FRAME) for frame in _frames(error)]},
        }
        for error in given["exception"]["values"]
    ]
    if _too_many(given["platform"], errors[-1]):
        return None
    return cast(Event, {**_pick(given, EVENT), "exception": {"values": errors}})


# endregion: allowed


def _pick(given: dict[str, Any], keys: tuple[str, ...]) -> Any:
    return {key: given[key] for key in keys if given.get(key) is not None}


def _frames(error: dict[str, Any]) -> list[dict[str, Any]]:
    return (error.get("stacktrace") or {}).get("frames") or []


def _too_many(platform: str, error: dict[str, Any]) -> bool:
    frames = _frames(error)
    ours = [frame for frame in frames if frame.get("in_app")] or frames or [{}]
    place = f"{error['type']}:{ours[-1].get('filename')}:{ours[-1].get('lineno')}:{ours[-1].get('colno')}"
    try:
        limiter.check(place, limit=1, seconds=SAME_PLACE_SECONDS)
        limiter.check(platform, limit=A_DAY[platform], seconds=86_400)
    except RateLimitedError:
        return True
    return False


def start_monitoring(settings: Settings) -> None:
    """Without SENTRY_DSN nothing starts, and `report` only writes to the log."""
    if dsn := settings.sentry_dsn.get_secret_value():
        sentry_sdk.init(
            dsn=dsn,
            environment=settings.env,
            release=settings.release or None,
            server_name="",
            before_send=only_code,
            # The library watches nothing by itself. It only gets the errors that `report` hands over.
            default_integrations=False,
            auto_enabling_integrations=False,
            auto_session_tracking=False,
            send_client_reports=False,
            max_breadcrumbs=0,
            data_collection={"stack_frame_variables": False},
        )


def finish_reports() -> None:
    """Wait a moment for reports that are still on their way. Call it before the process ends."""
    sentry_sdk.flush(timeout=3)


def report(event: str, error: BaseException, **facts: str) -> None:
    """Write an unexpected error to the log and send it to Sentry: its type and its place in the code.

    The message stays out of both, because a database error can quote the person's text.
    """
    if code := getattr(getattr(error, "orig", None), "sqlstate", None):
        facts["sqlstate"] = code
    log.error(event, error_type=type(error).__name__, place=_place(error), **facts)
    with sentry_sdk.new_scope() as scope:
        scope.set_tags({**structlog.contextvars.get_contextvars(), **facts, "event": event})
        scope.capture_exception(error)


def _place(error: BaseException) -> str:
    """The last line of our own code that the error passed."""
    places = [(Path(frame.filename), frame.lineno) for frame in traceback.extract_tb(error.__traceback__)]
    ours = [f"{path.relative_to(APP.parent).as_posix()}:{line}" for path, line in places if path.is_relative_to(APP)]
    return ours[-1] if ours else ""


def report_web(origin: str, *, type: str, page: str, frames: list[dict[str, Any]], digest: str) -> None:
    """The same for an error in the web app, which tells us its place. `frames` starts with the place that failed."""
    first = frames[0]
    log.error("web_error", error_type=type, page=page, place=f"{first['file']}:{first['line']}:{first['column']}")
    found = [
        {
            # With the full address Sentry finds the source map, which turns this place into a line of our source.
            # Files of the web server are not public, so they have no address.
            "filename": f"{origin}{frame['file']}" if frame["file"].startswith("/_next/") else frame["file"],
            "function": frame["function"],
            "lineno": frame["line"],
            "colno": frame["column"],
            "in_app": True,
        }
        for frame in reversed(frames)
    ]
    event = {
        "level": "error",
        "platform": "javascript",
        "tags": {"event": "web_error", "page": page} | ({"digest": digest} if digest else {}),
        "exception": {"values": [{"type": type, "stacktrace": {"frames": found}}]},
    }
    sentry_sdk.capture_event(cast(Event, event))
