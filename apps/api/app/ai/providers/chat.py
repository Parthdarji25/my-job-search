"""Groq, Cloudflare Workers AI and Ollama share one request format, the chat completions of OpenAI."""

import json
from typing import Any, Literal

import httpx

from app.ai.config import Model
from app.ai.providers.base import ProviderError, TextReply, TextRequest, VectorReply, post

GROQ_URL = "https://api.groq.com/openai/v1"
CLOUDFLARE_URL = "https://api.cloudflare.com/client/v4/accounts"

# strict: the provider guarantees JSON that fits. schema: it tries to. prompt: the schema is only part of the question.
JsonMode = Literal["strict", "schema", "prompt"]


def schema_note(request: TextRequest) -> str:
    """Tell a model without a JSON mode what to return."""
    shape = json.dumps(request.shape, separators=(",", ":"), ensure_ascii=False)
    return f"\n\nAnswer with one JSON object and nothing else. It must fit this JSON Schema:\n{shape}"


class ChatProvider:
    """One provider with an OpenAI-style address."""

    def __init__(
        self, http: httpx.AsyncClient, url: str, key: str, *, json_mode: JsonMode, limit_field: str = "max_tokens"
    ) -> None:
        self.http, self.url, self.json_mode, self.limit_field = http, url, json_mode, limit_field
        self.headers = {"Authorization": f"Bearer {key}"} if key else {}

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Ask one model once. Raises ProviderError."""
        system = request.system + (schema_note(request) if self.json_mode == "prompt" else "")
        body: dict[str, Any] = {
            "model": model.id,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": request.user}],
            self.limit_field: request.answer_tokens + model.reasoning_tokens,
            "temperature": request.temperature,
            **model.parameters,
        }
        if self.json_mode != "prompt":
            schema = {"name": request.shape_name, "strict": self.json_mode == "strict", "schema": request.shape}
            body["response_format"] = {"type": "json_schema", "json_schema": schema}
        data = await post(self.http, f"{self.url}/chat/completions", headers=self.headers, body=body)
        # Cloudflare's own routes wrap the answer in "result"; its OpenAI-style route may or may not.
        inner = data.get("result")
        return _read(inner if isinstance(inner, dict) else data)


class CloudflareVectors:
    """Cloudflare's own route for embedding models."""

    def __init__(self, http: httpx.AsyncClient, url: str, key: str) -> None:
        self.http, self.url, self.headers = http, url, {"Authorization": f"Bearer {key}"}

    async def embed(self, model: Model, texts: list[str]) -> VectorReply:
        """Return one vector per text. Raises ProviderError."""
        data = await post(self.http, f"{self.url}/run/{model.id}", headers=self.headers, body={"text": texts})
        inner = data.get("result")
        found = inner.get("data") if isinstance(inner, dict) else None
        return VectorReply(vectors=_vectors(found, len(texts)), input_tokens=None)


class OllamaVectors:
    """A local embedding model."""

    def __init__(self, http: httpx.AsyncClient, url: str) -> None:
        self.http, self.url = http, url

    async def embed(self, model: Model, texts: list[str]) -> VectorReply:
        """Return one vector per text. Raises ProviderError."""
        body = {"model": model.id, "input": texts}
        data = await post(self.http, f"{self.url}/api/embed", headers={}, body=body)
        count = data.get("prompt_eval_count")
        return VectorReply(
            vectors=_vectors(data.get("embeddings"), len(texts)),
            input_tokens=count if isinstance(count, int) else None,
        )


def _read(data: dict[str, Any]) -> TextReply:
    try:
        choice = data["choices"][0]
        text = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise ProviderError("busy") from None
    usage = data.get("usage")
    counts = usage if isinstance(usage, dict) else {}
    return TextReply(
        text=text if isinstance(text, str) else "",
        input_tokens=_count(counts.get("prompt_tokens")),
        output_tokens=_count(counts.get("completion_tokens")),
        cut_off=choice.get("finish_reason") == "length",
    )


def _count(value: Any) -> int | None:
    return value if isinstance(value, int) and value >= 0 else None


def _vectors(found: Any, wanted: int) -> list[list[float]]:
    """A wrong number of vectors would store one job's meaning under another job."""
    if not isinstance(found, list) or len(found) != wanted:
        raise ProviderError("busy")
    try:
        return [[float(number) for number in vector] for vector in found]
    except (TypeError, ValueError):
        raise ProviderError("busy") from None
