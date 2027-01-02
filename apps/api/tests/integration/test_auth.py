from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx
from fastapi import FastAPI
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import hash_token, pkce_challenge
from app.main import create_app
from app.models import IdempotencyKey, OAuthAccount, Session, User
from app.services.auth import AuthService
from app.services.oauth import GitHubClient, GoogleClient, Identity
from tests.conftest import ORIGIN, SignIn, make_client


class FakeProvider:
    def __init__(self, provider: str, subject: str, email: str) -> None:
        self.result = Identity(provider, subject, email, "Asha")
        self.verifier = ""

    def authorize_url(self, *, state: str, verifier: str, redirect_uri: str) -> str:
        self.verifier = verifier
        return f"https://provider.test/?state={state}&redirect_uri={redirect_uri}"

    async def identity(self, *, code: str, verifier: str, redirect_uri: str) -> Identity:
        assert verifier == self.verifier, "the verifier from the start of the flow must come back"
        return self.result


async def run_flow(
    client: httpx.AsyncClient, provider: str, *, link: bool = False, back_to: str | None = None
) -> httpx.Response:
    if link:
        start = await client.post(f"/api/auth/{provider}/link")
        assert start.status_code == 200
        url = start.json()["url"]
    else:
        start = await client.get(f"/api/auth/{provider}/start", params={"next": back_to} if back_to else None)
        assert start.status_code == 303
        url = start.headers["location"]
    state = parse_qs(urlsplit(url).query)["state"][0]
    return await client.get(f"/api/auth/{provider}/callback", params={"code": "abc", "state": state})


async def test_oauth_sign_in_creates_a_session(app: FastAPI, client: httpx.AsyncClient) -> None:
    app.state.oauth = {"google": FakeProvider("google", "g-1", "asha@example.com")}
    done = await run_flow(client, "google")
    assert done.headers["location"] == f"{ORIGIN}/home"
    cookie = next(c for c in done.headers.get_list("set-cookie") if c.startswith("jobpilot_session="))
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    me = await client.get("/api/auth/me")
    assert me.json()["email"] == "asha@example.com"
    assert me.json()["providers"] == ["google"]


async def test_sign_in_comes_back_to_the_page_it_started_from(app: FastAPI, client: httpx.AsyncClient) -> None:
    app.state.oauth = {"google": FakeProvider("google", "g-1", "asha@example.com")}
    page = "/jobs/7ff25a91-1bcd-4d8e-991b-11f68be60852?q=c%2B%2B&location=Pune"
    assert (await run_flow(client, "google", back_to=page)).headers["location"] == f"{ORIGIN}{page}"
    await client.get("/api/auth/google/start", params={"next": page})
    refused = await client.get("/api/auth/google/callback", params={"code": "abc", "state": "forged"})
    assert parse_qs(urlsplit(refused.headers["location"]).query) == {"error": ["invalid_state"], "next": [page]}


@pytest.mark.parametrize(
    "elsewhere",
    [
        "//evil.example",
        "/\\evil.example",
        "https://evil.example",
        "@evil.example",
        ".evil.example",
        "javascript:alert(1)",
        "/a\r\nSet-Cookie: x=1",
        "/" + "a" * 501,
    ],
)
async def test_sign_in_never_leads_to_another_site(app: FastAPI, client: httpx.AsyncClient, elsewhere: str) -> None:
    app.state.oauth = {"google": FakeProvider("google", "g-1", "asha@example.com")}
    assert (await run_flow(client, "google", back_to=elsewhere)).headers["location"] == f"{ORIGIN}/home"


async def test_callback_with_a_wrong_state_is_refused(app: FastAPI, client: httpx.AsyncClient) -> None:
    app.state.oauth = {"google": FakeProvider("google", "g-1", "asha@example.com")}
    await client.get("/api/auth/google/start")
    done = await client.get("/api/auth/google/callback", params={"code": "abc", "state": "forged"})
    assert "error=invalid_state" in done.headers["location"]
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_same_email_from_another_provider_is_not_linked_silently(
    app: FastAPI, client: httpx.AsyncClient, db: AsyncSession
) -> None:
    app.state.oauth = {
        "google": FakeProvider("google", "g-1", "asha@example.com"),
        "github": FakeProvider("github", "h-1", "asha@example.com"),
    }
    await run_flow(client, "google")
    async with make_client(app) as stranger:
        refused = await run_flow(stranger, "github")
        assert "error=account_link_required" in refused.headers["location"]
        assert (await stranger.get("/api/auth/me")).status_code == 401
    linked = await run_flow(client, "github", link=True)
    assert linked.headers["location"] == f"{ORIGIN}/settings?connected=1"
    accounts = (await db.scalars(select(OAuthAccount).where(OAuthAccount.subject.in_(["g-1", "h-1"])))).all()
    assert len({a.user_id for a in accounts}) == 1 and len(accounts) == 2


async def test_an_identity_cannot_be_linked_to_a_second_account(app: FastAPI, sign_in: SignIn) -> None:
    app.state.oauth = {"github": FakeProvider("github", "h-1", "asha@example.com")}
    first, second = await sign_in(), await sign_in()
    await run_flow(first, "github", link=True)
    assert "error=conflict" in (await run_flow(second, "github", link=True)).headers["location"]


async def test_only_the_hash_of_the_session_is_stored(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    token = client.cookies["jobpilot_session"]
    stored = await db.scalar(select(Session).where(Session.token_hash == hash_token(token)))
    assert stored is not None and token.encode() not in stored.token_hash


async def test_expired_session_is_signed_out(sign_in: SignIn, db: AsyncSession) -> None:
    client = await sign_in()
    await db.execute(update(Session).values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    await db.commit()
    response = await client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_signed_in"


async def test_the_cleanup_keeps_who_is_signed_in(sign_in: SignIn, settings: Settings, db: AsyncSession) -> None:
    here, gone = await sign_in("here@example.com"), await sign_in("gone@example.com")
    once = {"Idempotency-Key": "first-save"}
    for client in (here, gone):
        await client.post("/api/applications", json={"title": "Engineer", "company": "Acme"}, headers=once)
    (user,) = await db.scalars(select(User).where(User.email == "gone@example.com"))
    long_ago = datetime.now(UTC) - timedelta(days=31)
    await db.execute(update(Session).where(Session.user_id == user.id).values(expires_at=long_ago))
    await db.execute(update(IdempotencyKey).where(IdempotencyKey.user_id == user.id).values(created_at=long_ago))
    await db.commit()

    assert await AuthService(db, settings).clean_up() == {"ended_sessions": 1, "old_save_keys": 1}
    assert (await here.get("/api/auth/me")).status_code == 200
    assert await db.scalar(select(func.count()).select_from(IdempotencyKey)) == 1


async def test_sign_out_everywhere_ends_other_sessions_but_not_other_users(sign_in: SignIn) -> None:
    laptop, phone, other = await sign_in("a@example.com"), await sign_in("a@example.com"), await sign_in()
    assert (await laptop.post("/api/auth/sign-out-everywhere")).status_code == 204
    assert (await phone.get("/api/auth/me")).status_code == 401
    assert (await other.get("/api/auth/me")).status_code == 200


async def test_public_pages_learn_who_is_signed_in_without_an_error(client: httpx.AsyncClient, sign_in: SignIn) -> None:
    person = await sign_in()
    assert (await person.get("/api/auth/visitor")).json() == {"signed_in": True}
    for cookies in ({}, {"Cookie": "jobpilot_session=made-up"}):
        answer = await client.get("/api/auth/visitor", headers=cookies)
        assert (answer.status_code, answer.json()) == (200, {"signed_in": False})


async def test_sign_out_removes_the_session_on_the_server(sign_in: SignIn) -> None:
    client = await sign_in()
    token = client.cookies["jobpilot_session"]
    await client.post("/api/auth/sign-out")
    response = await client.get("/api/auth/me", headers={"Cookie": f"jobpilot_session={token}"})
    assert response.status_code == 401


@pytest.mark.parametrize("origin", ["https://evil.example", "null", None])
async def test_changes_from_another_site_are_refused(client: httpx.AsyncClient, origin: str | None) -> None:
    if origin is None:
        del client.headers["Origin"]
    else:
        client.headers["Origin"] = origin
    response = await client.post("/api/auth/test", json={"email": "a@example.com"})
    assert response.status_code == 403


async def test_test_sign_in_is_missing_unless_enabled(settings: Settings, app: FastAPI) -> None:
    off = create_app(settings.model_copy(update={"test_sign_in_enabled": False}))
    off.state.sessionmaker, off.state.oauth = app.state.sessionmaker, {}
    async with make_client(off) as client:
        assert (await client.post("/api/auth/test", json={"email": "a@example.com"})).status_code == 404
        assert (await client.get("/api/auth/options")).json() == {"providers": []}


@respx.mock
async def test_google_sends_the_verifier_and_needs_a_verified_email() -> None:
    token = respx.post("https://oauth2.googleapis.com/token").respond(json={"access_token": "t"})
    info = respx.get("https://openidconnect.googleapis.com/v1/userinfo")
    info.respond(json={"sub": "1", "email": "A@Example.com", "email_verified": True, "name": "A"})
    async with httpx.AsyncClient() as http:
        google = GoogleClient("id", "secret", http)
        url = google.authorize_url(state="s", verifier="v", redirect_uri="https://x/cb")
        assert parse_qs(urlsplit(url).query)["code_challenge"] == [pkce_challenge("v")]
        identity = await google.identity(code="c", verifier="v", redirect_uri="https://x/cb")
        assert identity.email == "a@example.com"
        assert parse_qs(token.calls.last.request.content.decode())["code_verifier"] == ["v"]
        info.respond(json={"sub": "1", "email": "a@example.com", "email_verified": False})
        with pytest.raises(Exception, match="no verified email"):
            await google.identity(code="c", verifier="v", redirect_uri="https://x/cb")


@respx.mock
async def test_github_uses_only_the_verified_primary_email() -> None:
    respx.post("https://github.com/login/oauth/access_token").respond(json={"access_token": "t"})
    respx.get("https://api.github.com/user").respond(json={"id": 7, "login": "asha", "name": None})
    emails = respx.get("https://api.github.com/user/emails")
    emails.respond(
        json=[
            {"email": "x@example.com", "primary": False, "verified": True},
            {"email": "asha@example.com", "primary": True, "verified": True},
        ]
    )
    async with httpx.AsyncClient() as http:
        github = GitHubClient("id", "secret", http)
        identity = await github.identity(code="c", verifier="v", redirect_uri="https://x/cb")
        assert identity == Identity("github", "7", "asha@example.com", "asha")
        emails.respond(json=[{"email": "asha@example.com", "primary": True, "verified": False}])
        with pytest.raises(Exception, match="no verified primary email"):
            await github.identity(code="c", verifier="v", redirect_uri="https://x/cb")


async def test_another_site_cannot_start_linking(app: FastAPI, sign_in: SignIn) -> None:
    app.state.oauth = {"github": FakeProvider("github", "attacker", "attacker@example.com")}
    victim = await sign_in()
    victim.headers["Origin"] = "https://evil.example"
    assert (await victim.post("/api/auth/github/link")).status_code == 403
    start = await victim.get("/api/auth/github/start", params={"link": True})
    state = parse_qs(urlsplit(start.headers["location"]).query)["state"][0]
    await victim.get("/api/auth/github/callback", params={"code": "abc", "state": state})
    assert (await victim.get("/api/auth/me")).json()["email"] == "attacker@example.com", "a new account, not a link"


async def test_linking_stops_when_the_account_changed(app: FastAPI, sign_in: SignIn) -> None:
    app.state.oauth = {"github": FakeProvider("github", "h-1", "x@example.com")}
    first, second = await sign_in(), await sign_in()
    url = (await first.post("/api/auth/github/link")).json()["url"]
    state = parse_qs(urlsplit(url).query)["state"][0]
    cookies = f"jobpilot_oauth={first.cookies['jobpilot_oauth']}; jobpilot_session={second.cookies['jobpilot_session']}"
    done = await second.get(
        "/api/auth/github/callback", params={"code": "abc", "state": state}, headers={"Cookie": cookies}
    )
    assert "error=conflict" in done.headers["location"]


async def test_production_cookies_are_secure_and_host_only(settings: Settings, app: FastAPI) -> None:
    production = settings.model_copy(update={"env": "production", "test_sign_in_enabled": False})
    live = create_app(production)
    live.state.sessionmaker = app.state.sessionmaker
    live.state.oauth = {"google": FakeProvider("google", "g-9", "host@example.com")}
    async with make_client(live) as client:
        start = await client.get("/api/auth/google/start")
    cookie = start.headers["set-cookie"]
    assert cookie.startswith("__Host-jobpilot_oauth=") and "Secure" in cookie and "HttpOnly" in cookie
