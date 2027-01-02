from collections.abc import AsyncIterator

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import middleware
from app.api.deps import SESSION_COOKIE
from app.core.config import Settings
from app.main import create_app
from app.models import Application, ApplicationEvent, Company, Job, User
from tests.conftest import SignIn, make_client


async def test_health(client: httpx.AsyncClient) -> None:
    assert (await client.get("/api/health/live")).json() == {"status": "ok"}
    assert (await client.get("/api/health/ready")).json() == {"status": "ok"}


async def test_errors_use_one_shape(client: httpx.AsyncClient) -> None:
    missing = await client.get("/api/nothing", headers={"X-Request-ID": "request-1234"})
    assert missing.status_code == 404
    assert missing.json()["error"]["request_id"] == "request-1234" == missing.headers["x-request-id"]
    invalid = await client.post("/api/auth/test", json={"email": "nope", "user_id": "1"})
    assert invalid.status_code == 422
    assert set(invalid.json()["error"]["fields"]) == {"email", "user_id"}


async def test_field_errors_say_what_to_do(sign_in: SignIn) -> None:
    person = await sign_in()
    wrong = {
        "title": "  ",
        "location": "x" * 501,
        "salary_min": "a lot",
        "salary_max": -1,
        "salary_currency": "rupees",
        "applied_at": "3 November",
        "next_follow_up_at": "2026-11-03",
        "url": "ftp://juniper.example",
        "stage": "dreaming",
        "contact": {"name": "Nila Marrow", "email": "nila"},
        "user_id": "somebody-else",
    }
    answer = await person.post("/api/applications", json=wrong)
    assert answer.status_code == 422
    assert answer.json()["error"]["fields"] == {
        "title": "Fill in this field.",
        "company": "Fill in this field.",
        "location": "Use at most 500 characters.",
        "salary_min": "Enter a number.",
        "salary_max": "Enter 0 or more.",
        "salary_currency": "Use the three letters of the currency, such as INR or EUR.",
        "applied_at": "Enter a date such as 2026-11-03.",
        "next_follow_up_at": "Enter a date and a time.",
        "url": "Enter a full web link that starts with https://",
        "stage": "Choose one of these: saved, applied, screening, interview, offer, accepted, rejected or withdrawn.",
        "contact.email": "An email address must have an @-sign.",
        "user_id": "We do not know this field.",
    }
    short = await person.post("/api/agents/runs", json={"agent": "email", "text": "Hello"})
    assert short.json()["error"]["fields"] == {"text": "Write at least 20 characters."}


async def test_unexpected_errors_hide_details(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    app = create_app(settings)

    @app.get("/api/broken")
    async def broken() -> None:
        raise RuntimeError("private detail")

    async with make_client(app) as client:
        response = await client.get("/api/broken")
    output = capsys.readouterr()
    assert response.status_code == 500 and response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert "private detail" not in response.text + output.out + output.err
    assert "RuntimeError" in output.out


async def test_a_sleeping_database_means_try_again(settings: Settings) -> None:
    nowhere = SecretStr("postgresql+psycopg://jobpilot:local-only@127.0.0.1:1/jobpilot")
    app = create_app(settings.model_copy(update={"database_url": nowhere}))
    async with app.router.lifespan_context(app), make_client(app) as client:
        client.cookies.set(SESSION_COOKIE, "x" * 43)
        response = await client.get("/api/home")
    assert response.status_code == 503 and response.json()["error"]["code"] == "unavailable"


async def test_invisible_nul_is_a_field_error(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/auth/test", json={"email": "a@example.com", "name": "a\x00b"})
    assert response.status_code == 422 and "name" in response.json()["error"]["fields"]


@pytest.mark.parametrize("streamed", [False, True])
async def test_a_huge_request_is_refused(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch, *, streamed: bool
) -> None:
    monkeypatch.setattr(middleware, "MAX_BODY_BYTES", 1_000)
    sent = 0

    async def pieces() -> AsyncIterator[bytes]:
        nonlocal sent
        for _ in range(100):
            sent += 1
            yield b"a" * 100

    headers = {"Content-Type": "application/json"}
    content = pieces() if streamed else b"a" * 10_000
    response = await client.post("/api/auth/test", content=content, headers=headers)
    assert response.status_code == 413 and response.json()["error"]["code"] == "too_large"
    assert "x-request-id" in response.headers and sent < 100


async def test_security_headers_and_hidden_docs(client: httpx.AsyncClient, settings: Settings) -> None:
    headers = (await client.get("/api/health/live")).headers
    assert "default-src 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    production = settings.model_copy(update={"env": "production", "test_sign_in_enabled": False})
    async with make_client(create_app(production)) as live:
        assert (await live.get("/api/docs")).status_code == 404
        assert (await live.get("/api/openapi.json")).status_code == 404
        assert "max-age" in (await live.get("/api/health/live")).headers["strict-transport-security"]


async def make_application(db: AsyncSession) -> Application:
    user = User(email="events@example.com", name="")
    db.add(user)
    await db.flush()
    application = Application(user_id=user.id, title="Engineer", company="Northwind", duplicate_key="k")
    db.add(application)
    await db.flush()
    return application


async def test_history_cannot_be_rewritten(db: AsyncSession) -> None:
    application = await make_application(db)
    event = ApplicationEvent(user_id=application.user_id, application_id=application.id, kind="created")
    db.add(event)
    await db.flush()
    with pytest.raises(DBAPIError, match="immutable"):
        await db.execute(text("UPDATE application_events SET kind = 'changed' WHERE id = :id"), {"id": event.id})


async def test_database_refuses_an_applied_stage_without_a_date(db: AsyncSession) -> None:
    application = await make_application(db)
    application.stage = "applied"
    with pytest.raises(IntegrityError, match="applied_has_date"):
        await db.flush()


async def test_database_refuses_a_manual_job_without_an_owner(db: AsyncSession) -> None:
    company = Company(name="Northwind", normalized_name="northwind")
    db.add(company)
    await db.flush()
    db.add(Job(source="manual", external_id="1", company_id=company.id, title="T", dedupe_key="d", content_hash="c"))
    with pytest.raises(IntegrityError, match="manual_has_owner"):
        await db.flush()
