"""What every AI provider offers. The router knows only these types, so tests can use a fake."""

from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from app.ai.config import Model

# limit: too many requests. busy: a fault on their side. slow: no answer in time. refused: our key or request.
# unfit: the model could not produce the wanted JSON.
Problem = Literal["limit", "busy", "slow", "refused", "unfit"]
# The router stops a call earlier, after the seconds in models.yaml.
LONGEST = 130
SLOW_STATUS = {408, 504}
BUSY_STATUS = {498, 500, 502, 503}
# Cloudflare answers 429 for both of these: the free amount of today is used up, and no computer is free right now.
CLOUDFLARE_DAY_USED_UP = 3036
CLOUDFLARE_NO_CAPACITY = 3040


class ProviderError(Exception):
    """A call that gave no answer. It never holds the provider's own text, which can repeat the prompt."""

    def __init__(
        self,
        problem: Problem,
        *,
        status: int | None = None,
        retry_after: float | None = None,
        until_tomorrow: bool = False,
    ) -> None:
        super().__init__(f"{problem} ({status})" if status else problem)
        self.problem = problem
        self.status = status
        self.retry_after = retry_after
        self.until_tomorrow = until_tomorrow


@dataclass(frozen=True)
class TextRequest:
    """One question. `shape` is the JSON Schema that the answer must fit."""

    system: str
    user: str
    shape_name: str
    shape: dict[str, Any]
    answer_tokens: int
    temperature: float


@dataclass(frozen=True)
class TextReply:
    """Token counts are None when the provider did not report them."""

    text: str
    input_tokens: int | None
    output_tokens: int | None
    cut_off: bool = False


@dataclass(frozen=True)
class VectorReply:
    vectors: list[list[float]]
    input_tokens: int | None


class TextProvider(Protocol):
    """Answers a question with text."""

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Ask one model once. Raises ProviderError."""
        ...


class VectorProvider(Protocol):
    """Turns texts into vectors."""

    async def embed(self, model: Model, texts: list[str]) -> VectorReply:
        """Return one vector per text, in the same order. Raises ProviderError."""
        ...


def seconds(value: str | None) -> float | None:
    """Read a Retry-After header. Only the form in seconds is used by these providers."""
    try:
        return max(0.0, float(value)) if value else None
    except ValueError:
        return None


async def post(http: httpx.AsyncClient, url: str, *, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    """Send JSON and return the JSON answer, or raise a ProviderError that names the kind of problem."""
    try:
        response = await http.post(url, headers=headers, json=body, timeout=LONGEST)
    except httpx.TimeoutException:
        raise ProviderError("slow") from None
    except httpx.HTTPError:
        raise ProviderError("busy") from None
    status, wait = response.status_code, seconds(response.headers.get("retry-after"))
    try:
        data = response.json()
    except ValueError:
        data = None
    if status == 429:
        codes = _cloudflare_codes(data)
        if CLOUDFLARE_NO_CAPACITY in codes:
            raise ProviderError("busy", status=status, retry_after=wait)
        used_up = CLOUDFLARE_DAY_USED_UP in codes
        raise ProviderError("limit", status=status, retry_after=wait, until_tomorrow=used_up)
    if status in SLOW_STATUS:
        raise ProviderError("slow", status=status)
    if status in BUSY_STATUS or status > 504:
        raise ProviderError("busy", status=status, retry_after=wait)
    if status >= 400:
        raise ProviderError("unfit" if status == 400 and _schema_failed(data) else "refused", status=status)
    if not isinstance(data, dict):
        raise ProviderError("busy", status=status)
    return data


def _cloudflare_codes(data: Any) -> set[Any]:
    errors = data.get("errors") if isinstance(data, dict) else None
    return {error.get("code") for error in errors if isinstance(error, dict)} if isinstance(errors, list) else set()


def _schema_failed(data: Any) -> bool:
    """Groq answers 400 when the model's JSON does not fit the schema. That is the model's fault, not ours."""
    error = data.get("error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return False
    words = f"{error.get('code', '')} {error.get('message', '')}".lower()
    return "json_validate_failed" in words or "does not match the expected schema" in words
