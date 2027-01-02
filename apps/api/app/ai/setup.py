"""Connects the AI settings with the keys that this server has."""

from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import AIConfig, ai_config
from app.ai.embeddings import Embedder
from app.ai.providers.base import TextProvider, VectorProvider
from app.ai.providers.chat import CLOUDFLARE_URL, GROQ_URL, ChatProvider, CloudflareVectors, OllamaVectors
from app.ai.providers.fake import FakeText, FakeVectors
from app.ai.providers.gemini import GeminiProvider
from app.ai.router import AIProvider
from app.core.config import Settings


def make_ai(
    settings: Settings, http: httpx.AsyncClient, sessions: async_sessionmaker[AsyncSession]
) -> tuple[AIProvider, Embedder]:
    """Build the router and the vector maker. A provider without a key is left out, so its models are skipped."""
    config: AIConfig = ai_config()
    if settings.ai_fake_answers:
        config = config.without_limits()
        fake = FakeText(Path(settings.ai_fake_answers))
        vectors = FakeVectors(config.embeddings.dimensions)
        return AIProvider(config, {"groq": fake, "cloudflare": fake}, sessions), Embedder(config, vectors, sessions)

    text: dict[str, TextProvider] = {}
    vector: VectorProvider | None = None
    if key := settings.groq_api_key.get_secret_value():
        text["groq"] = ChatProvider(http, GROQ_URL, key, json_mode="strict", limit_field="max_completion_tokens")
    if (token := settings.cloudflare_api_token.get_secret_value()) and settings.cloudflare_account_id:
        address = f"{CLOUDFLARE_URL}/{settings.cloudflare_account_id}/ai"
        # Their list of models with a JSON mode does not name these models, so the schema goes into the question.
        text["cloudflare"] = ChatProvider(http, f"{address}/v1", token, json_mode="prompt")
        vector = CloudflareVectors(http, address, token)
    if key := settings.gemini_api_key.get_secret_value():
        text["gemini"] = GeminiProvider(http, key)
    if settings.ollama_url:
        config = config.with_local(settings.ollama_model, settings.ollama_embedding_model)
        address = settings.ollama_url.rstrip("/")
        text["ollama"] = ChatProvider(http, f"{address}/v1", "", json_mode="schema")
        vector = OllamaVectors(http, address)
    return AIProvider(config, text, sessions), Embedder(config, vector, sessions)
