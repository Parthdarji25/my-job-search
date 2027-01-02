import time
from collections import OrderedDict

from app.core.errors import RateLimitedError

MAX_KEYS = 10_000


class RateLimiter:
    """Fixed-window limiter in memory. The free host runs exactly one process, so no shared store is needed."""

    def __init__(self) -> None:
        self._hits: OrderedDict[str, tuple[float, int]] = OrderedDict()

    # region: check
    def check(self, key: str, *, limit: int, seconds: int) -> None:
        now = time.monotonic()
        started, count = self._hits.get(key, (now, 0))
        if now - started >= seconds:
            started, count = now, 0
        if count >= limit:
            wait = max(1, int(seconds - (now - started)) + 1)
            raise RateLimitedError(f"Too many requests. Try again in {wait} seconds.", retry_after=wait)
        self._hits[key] = (started, count + 1)
        self._hits.move_to_end(key)
        while len(self._hits) > MAX_KEYS:
            self._hits.popitem(last=False)

    # endregion: check
