"""The only way a source reaches the network: fixed hosts, polite speed, retries and a size limit."""

import asyncio
import json
import random
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any
from urllib.parse import urlsplit

import httpx

MAX_BYTES = 80_000_000
ATTEMPTS = 3
RETRY_STATUS = {408, 429, 500, 502, 503, 504}
USER_AGENT = "job-board-reader/1.0"  # Names no project and no person: requests to other sites carry no private details.


class SourceError(Exception):
    """A source could not be read. The message is short and safe to store."""


class SourceClient:
    """Reads JSON from an allowlist of hosts."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        hosts: frozenset[str],
        *,
        pause: Mapping[str, float] | None = None,
        attempts: int = ATTEMPTS,
        timeout: float = 30.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self.http, self.hosts, self.pause, self.sleep = http, hosts, dict(pause or {}), sleep
        self.attempts, self.timeout = attempts, timeout
        self.last: dict[str, float] = {}
        self.locks: dict[str, asyncio.Lock] = {}

    async def json(self, url: str, params: Mapping[str, Any] | None = None) -> Any:
        """Read one document. Raises SourceError for another host, a failure that does not pass, or broken JSON."""
        # region: allowlist
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme != "https" or host not in self.hosts:
            raise SourceError("This address is not on the list of allowed hosts")
        # endregion: allowlist
        problem = ""
        # region: retry
        for attempt in range(self.attempts):
            wait = 2.0**attempt + random.random()  # noqa: S311 - spreads retries, not a secret
            try:
                await self._wait_for_turn(host)
                status, headers, body = await self._read(url, params)
            except httpx.HTTPError as error:
                problem = f"no answer ({type(error).__name__})"
            else:
                if status == 200:
                    try:
                        return json.loads(body)
                    except ValueError as error:
                        raise SourceError("the answer is not JSON") from error
                problem = f"answered {status}"
                if status not in RETRY_STATUS:
                    break
                given = headers.get("retry-after", "")
                wait = min(float(given), 60.0) if given.isdigit() else wait
            if attempt < self.attempts - 1:
                await self.sleep(wait)
        raise SourceError(problem)
        # endregion: retry

    async def _wait_for_turn(self, host: str) -> None:
        gap = self.pause.get(host)
        if gap is None:
            return
        async with self.locks.setdefault(host, asyncio.Lock()):
            due = self.last.get(host, 0.0) + gap - time.monotonic()
            if due > 0:
                await self.sleep(due)
            self.last[host] = time.monotonic()

    async def _read(self, url: str, params: Mapping[str, Any] | None) -> tuple[int, httpx.Headers, bytes]:
        # Redirects are not followed, because one could lead away from the allowed hosts.
        request = {"headers": {"User-Agent": USER_AGENT}, "timeout": self.timeout, "follow_redirects": False}
        async with self.http.stream("GET", url, params=params, **request) as answer:  # type: ignore[arg-type]
            body = bytearray()
            async for chunk in answer.aiter_bytes():
                body += chunk
                if len(body) > MAX_BYTES:
                    raise SourceError("the answer is too large")
            return answer.status_code, answer.headers, bytes(body)
