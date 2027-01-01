"""Google Gemini. Its free plan may use what it receives to improve products, so it gets public job text only."""

from typing import Any

import httpx

from app.ai.config import Model
from app.ai.providers.base import ProviderError, TextReply, TextRequest, post

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider:
    """The generateContent method with a JSON Schema for the answer."""

    def __init__(self, http: httpx.AsyncClient, key: str) -> None:
        # A header, because a key in the address would end up in logs.
        self.http, self.headers = http, {"x-goog-api-key": key}

    async def complete(self, model: Model, request: TextRequest) -> TextReply:
        """Ask one model once. Raises ProviderError."""
        body = {
            "systemInstruction": {"parts": [{"text": request.system}]},
            "contents": [{"role": "user", "parts": [{"text": request.user}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "responseJsonSchema": request.shape,
                "maxOutputTokens": request.answer_tokens + model.reasoning_tokens,
                "temperature": request.temperature,
                "thinkingConfig": {"thinkingLevel": "MINIMAL"},
            },
        }
        url = f"{GEMINI_URL}/models/{model.id}:generateContent"
        return _read(await post(self.http, url, headers=self.headers, body=body))


def _read(data: dict[str, Any]) -> TextReply:
    try:
        candidate = data["candidates"][0]
        parts = candidate.get("content", {}).get("parts", [])
        text = "".join(part.get("text", "") for part in parts)
    except (KeyError, IndexError, TypeError, AttributeError):
        # A blocked question has no candidates. Another provider may still answer it.
        raise ProviderError("refused") from None
    usage = data.get("usageMetadata")
    counts = usage if isinstance(usage, dict) else {}
    answer = [counts.get("candidatesTokenCount"), counts.get("thoughtsTokenCount")]
    return TextReply(
        text=text,
        input_tokens=counts.get("promptTokenCount"),
        output_tokens=sum(n for n in answer if isinstance(n, int)) if counts else None,
        cut_off=candidate.get("finishReason") == "MAX_TOKENS",
    )
