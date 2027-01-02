import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from starlette.requests import Request
from structlog.testing import capture_logs

from app.api.deps import client_ip
from app.api.middleware import install_middleware
from app.core import ratelimit
from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.core.security import hash_token, pkce_challenge


def request_from(forwarded: str) -> Request:
    headers = [(b"x-forwarded-for", forwarded.encode())]
    return Request({"type": "http", "headers": headers, "client": ("10.0.0.1", 1)})


def test_forwarded_address_is_ignored_without_trusted_proxies() -> None:
    assert client_ip(request_from("6.6.6.6"), 0) == "10.0.0.1"


def test_only_the_address_added_by_our_proxy_counts() -> None:
    assert client_ip(request_from("6.6.6.6, 203.0.113.9"), 1) == "203.0.113.9"


def test_short_forwarded_chain_falls_back_to_the_connection() -> None:
    assert client_ip(request_from("6.6.6.6"), 2) == "10.0.0.1"


async def test_the_log_shows_how_many_addresses_came_along_and_none_of_them() -> None:
    settings = Settings(env="test")
    app = FastAPI()
    install_middleware(app, settings)
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        with capture_logs() as lines:
            await client.get("/nowhere", headers={"X-Forwarded-For": "203.0.113.9, 10.1.1.1, 10.2.2.2"})
    assert [(line["event"], line["forwarded"]) for line in lines] == [("request", 3)]
    assert "203.0.113.9" not in str(lines)


def test_rate_limit_blocks_then_resets(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: now)
    limiter = ratelimit.RateLimiter()
    limiter.check("a", limit=2, seconds=60)
    limiter.check("a", limit=2, seconds=60)
    limiter.check("b", limit=2, seconds=60)
    with pytest.raises(RateLimitedError) as caught:
        limiter.check("a", limit=2, seconds=60)
    assert 1 <= caught.value.retry_after <= 61
    now = 161.0
    limiter.check("a", limit=2, seconds=60)


def test_pkce_matches_the_rfc_7636_example() -> None:
    assert (
        pkce_challenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"
    )


def test_token_hash_does_not_contain_the_token() -> None:
    assert b"secret" not in hash_token("secret")
    assert len(hash_token("secret")) == 32
