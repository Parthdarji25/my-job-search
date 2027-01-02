"""Crash reports: they arrive with the place in the code, and never with a person's text."""

import gzip
import logging
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, ClassVar

import httpx
import pytest
import sentry_sdk
from fastapi import FastAPI
from pydantic import SecretStr
from sentry_sdk.envelope import Envelope
from sentry_sdk.transport import Transport
from sqlalchemy import text

from app.agents.graphs import match
from app.api.deps import DbDep
from app.core import monitoring
from app.core.config import Settings
from app.core.monitoring import report, start_monitoring
from app.core.ratelimit import RateLimiter
from app.jobs import report_test
from app.main import create_app
from tests.ai import Answers
from tests.conftest import SignIn, make_client
from tests.integration.conftest import Add, RunAgent, UseAI
from tests.integration.test_agent_match import NOTES, PROFILE, TEXT

WORDS = "Tidewater-Resume-4711"
CHUNK = {"file": "/_next/static/chunks/0a1b.js", "function": "save", "line": 1, "column": 2345}
WEB = {"type": "TypeError", "page": "/applications/[id]", "frames": [CHUNK, {**CHUNK, "column": 99, "function": "run"}]}


class Mailbox(Transport):
    """Stands in for Sentry and keeps everything that would have been sent."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[Envelope] = []

    def capture_envelope(self, envelope: Envelope) -> None:
        self.sent.append(envelope)

    @property
    def events(self) -> list[dict[str, Any]]:
        return [item.payload.json for envelope in self.sent for item in envelope.items if item.payload.json]

    @property
    def text(self) -> str:
        return " ".join(envelope.serialize().decode() for envelope in self.sent)


@pytest.fixture
def sentry(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Iterator[Mailbox]:
    """The real library with the real settings. Only the part that uses the network is replaced."""
    monkeypatch.setattr(monitoring, "limiter", RateLimiter())
    dsn = SecretStr("https://public@o1.ingest.de.sentry.io/2")
    start_monitoring(settings.model_copy(update={"sentry_dsn": dsn, "release": "abc1234"}))
    client, mailbox = sentry_sdk.get_client(), Mailbox()
    client.transport.kill()
    client.transport = mailbox
    yield mailbox
    sentry_sdk.get_global_scope().set_client(None)


class Inbox(BaseHTTPRequestHandler):
    """Sentry's side of the network, on this computer."""

    received: ClassVar[list[bytes]] = []

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.received.append(gzip.decompress(body) if self.headers.get("Content-Encoding") == "gzip" else body)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *_: Any) -> None: ...


def test_a_report_travels_over_the_network(
    settings: Settings, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(monitoring, "limiter", RateLimiter())
    with HTTPServer(("127.0.0.1", 0), Inbox) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        dsn = SecretStr(f"http://public@127.0.0.1:{server.server_port}/1")
        named = settings.model_copy(update={"sentry_dsn": dsn, "app_name": WORDS})
        monkeypatch.setattr(report_test, "get_settings", lambda: named)
        try:
            assert report_test.main() == 0
        finally:
            sentry_sdk.get_global_scope().set_client(None)
            server.shutdown()
    [body] = Inbox.received
    assert b'"type":"RuntimeError"' in body and WORDS.encode() not in body

    monkeypatch.setattr(report_test, "get_settings", lambda: settings)
    assert report_test.main() == 1 and "SENTRY_DSN is not set" in capsys.readouterr().out


@pytest.fixture
def broken_app(settings: Settings, sentry: Mailbox, app: FastAPI) -> FastAPI:
    broken = create_app(settings)
    broken.state.sessionmaker = app.state.sessionmaker

    @broken.post("/api/broken/{name}")
    async def fail(name: str, body: dict[str, str]) -> None:
        resume = body["resume"]
        try:
            int(resume)
        except ValueError as error:
            raise RuntimeError(f"Could not save {resume} of {name}") from error

    @broken.post("/api/broken-query")
    async def fail_in_the_database(body: dict[str, str], db: DbDep) -> None:
        await db.execute(text("SELECT CAST(:value AS integer)"), {"value": body["resume"]})

    return broken


async def test_a_report_has_the_place_and_none_of_the_persons_text(broken_app: FastAPI, sentry: Mailbox) -> None:
    async with make_client(broken_app) as client:
        client.cookies.set("jobpilot_session", WORDS)
        answer = await client.post(
            f"/api/broken/{WORDS}?q={WORDS}",
            json={"resume": WORDS},
            headers={"X-Request-ID": "request-1234", "User-Agent": WORDS, "Authorization": f"Bearer {WORDS}"},
        )
    assert answer.status_code == 500
    [event] = sentry.events
    assert [error["type"] for error in event["exception"]["values"]] == ["ValueError", "RuntimeError"]
    last = event["exception"]["values"][-1]["stacktrace"]["frames"][-1]
    assert (last["function"], last["lineno"] > 0) == ("fail", True) and "raise RuntimeError" in last["context_line"]
    assert event["tags"] == {
        "request_id": "request-1234",
        "event": "unhandled_error",
        "method": "POST",
        "route": "/api/broken/{name}",
    }
    assert (event["release"], event["environment"]) == ("abc1234", "test")
    assert WORDS not in sentry.text
    assert set(event) == {*monitoring.EVENT, "exception"}


async def test_a_database_error_reports_its_code_and_not_its_values(broken_app: FastAPI, sentry: Mailbox) -> None:
    async with make_client(broken_app) as client:
        assert (await client.post("/api/broken-query", json={"resume": WORDS})).status_code == 500
    [event] = sentry.events
    assert event["tags"]["sqlstate"] == "22P02" and event["exception"]["values"][-1]["type"] == "DataError"
    assert WORDS not in sentry.text


async def test_one_broken_place_reports_itself_once_in_a_while(broken_app: FastAPI, sentry: Mailbox) -> None:
    """The free plan takes a limited number a month, and one bad hour must not use it up."""
    async with make_client(broken_app) as client:
        for _ in range(3):
            assert (await client.post("/api/broken/a", json={"resume": "x"})).status_code == 500
        await client.post("/api/broken-query", json={"resume": "x"})
    assert [event["exception"]["values"][-1]["type"] for event in sentry.events] == ["RuntimeError", "DataError"]


def test_a_day_has_a_limit(sentry: Mailbox, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(monitoring, "A_DAY", {"python": 2, "javascript": 1})
    for name in ("KeyErrorA", "KeyErrorB", "KeyErrorC"):
        report("test", type(name, (KeyError,), {})())
    monitoring.report_web("https://x.example", **WEB, digest="")
    assert [event["exception"]["values"][-1]["type"] for event in sentry.events] == [
        "KeyErrorA",
        "KeyErrorB",
        "TypeError",
    ]


def test_without_a_key_only_the_log_knows(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    start_monitoring(settings)
    assert not sentry_sdk.is_initialized()
    try:
        monitoring.only_code({}, {})
    except KeyError as error:
        report("import failed", error, source="lever")
    line = capsys.readouterr().out
    assert "KeyError" in line and "lever" in line and "app/core/monitoring.py:" in line


async def test_a_log_line_is_no_report(sentry: Mailbox) -> None:
    """Libraries log addresses and values. Nothing is collected unless our code hands it over."""
    logging.getLogger("httpx").error("GET https://example.com/?email=%s", WORDS)
    assert not sentry.sent


async def test_a_bug_in_an_agent_says_which_one(
    sentry: Mailbox, sign_in: SignIn, add: Add, use_ai: UseAI, run_agent: RunAgent, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: Any) -> None:
        raise KeyError(WORDS)

    monkeypatch.setattr(match, "check_match", broken)
    use_ai(groq=Answers(MatchNotes=NOTES))
    client, job = await sign_in(), await add(text=TEXT)
    await client.patch("/api/profile", json=PROFILE)
    run = await run_agent(client, "match", job_id=str(job.id))
    [event] = sentry.events
    assert (event["tags"]["event"], event["tags"]["agent"]) == ("run failed", "match")
    assert event["tags"]["run_id"] == run["id"] and WORDS not in sentry.text


async def test_the_web_app_reports_where_it_broke(
    client: httpx.AsyncClient, sentry: Mailbox, capsys: pytest.CaptureFixture[str], settings: Settings
) -> None:
    assert (await client.post("/api/errors", json={**WEB, "digest": "1234567"})).status_code == 204
    [event] = sentry.events
    assert (event["platform"], event["tags"]["page"]) == ("javascript", "/applications/[id]")
    assert event["tags"]["digest"] == "1234567"
    [error] = event["exception"]["values"]
    places = [(frame["filename"], frame["colno"]) for frame in error["stacktrace"]["frames"]]
    # Sentry wants the place that failed at the end.
    assert places == [(f"{settings.web_origin}{CHUNK['file']}", 99), (f"{settings.web_origin}{CHUNK['file']}", 2345)]
    assert "0a1b.js:1:2345" in capsys.readouterr().out


async def test_a_page_that_broke_on_the_web_server_is_reported_too(client: httpx.AsyncClient, sentry: Mailbox) -> None:
    file = "/.next/server/chunks/ssr/apps_web_src_app_(public)_jobs_[id]_page_tsx_0qcs97._.js"
    frames = [{"file": file, "function": "Module.generateMetadata", "line": 1, "column": 1908}]
    sent = await client.post("/api/errors", json={"type": "TypeError", "page": "/jobs/[id]", "frames": frames})
    assert sent.status_code == 204
    [event] = sentry.events
    assert event["exception"]["values"][0]["stacktrace"]["frames"][0]["filename"] == file


@pytest.mark.parametrize(
    "change",
    [
        {"type": f"Could not save {WORDS}"},
        {"page": "/applications/6b7f2c1e-0d4b-4a57-9f0e-1c2d3e4f5a6b"},
        {"page": "/questions?topic=Kafka"},
        {"digest": "a sentence with words"},
        {"message": WORDS},
        {"frames": []},
        {"frames": [{**CHUNK, "file": "https://elsewhere.example/a.js"}]},
        {"frames": [{**CHUNK, "file": "/_next/static/../../private.js?name=x"}]},
        {"frames": [{**CHUNK, "function": "my name is"}]},
        {"frames": [CHUNK] * 31},
    ],
)
async def test_a_web_report_has_no_room_for_text(
    client: httpx.AsyncClient, sentry: Mailbox, change: dict[str, Any]
) -> None:
    assert (await client.post("/api/errors", json={**WEB, **change})).status_code == 422
    assert not sentry.sent


async def test_web_reports_are_limited_and_come_from_our_site(client: httpx.AsyncClient, sentry: Mailbox) -> None:
    elsewhere = await client.post("/api/errors", json=WEB, headers={"Origin": "https://elsewhere.example"})
    assert elsewhere.status_code == 403
    codes = [(await client.post("/api/errors", json=WEB)).status_code for _ in range(11)]
    assert codes == [204] * 10 + [429] and len(sentry.events) == 1


async def test_a_problem_at_sentry_never_reaches_the_person(
    broken_app: FastAPI, sentry: Mailbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    def down(_: Envelope) -> None:
        raise ConnectionError("Sentry is down")

    monkeypatch.setattr(sentry, "capture_envelope", down)
    async with make_client(broken_app) as client:
        answer = await client.post("/api/broken/a", json={"resume": "x"})
    assert (answer.status_code, answer.json()["error"]["code"]) == (500, "internal")
