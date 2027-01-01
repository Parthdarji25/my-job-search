"""Turns texts into vectors, always with one model, because vectors of two models cannot be compared."""

import asyncio
import time
from collections.abc import Callable
from datetime import datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import AIConfig
from app.ai.providers.base import ProviderError, VectorProvider
from app.ai.quotas import Blocked, Quotas, utc_now
from app.ai.tokens import count
from app.core.errors import AIUnavailableError
from app.core.redact import redact

log = structlog.get_logger()


class Embedder:
    """Makes vectors within the amount kept for them."""

    def __init__(
        self,
        config: AIConfig,
        provider: VectorProvider | None,
        sessions: async_sessionmaker[AsyncSession],
        *,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        self.config, self.provider, self.now = config, provider, now
        self.model = config.models[config.embeddings.model]
        self.quotas = Quotas(sessions, config)

    @property
    def ready(self) -> bool:
        return self.provider is not None

    @property
    def name(self) -> str:
        """The model name that is stored beside each vector."""
        return self.model.name

    async def embed(self, texts: list[str], *, seconds: float | None = None) -> list[list[float]]:
        """One vector per text, in the same order, for at most `texts_per_call` texts.

        Contact details are removed first. `seconds` is for callers who cannot wait as long as the settings allow.
        Raises AIUnavailableError; the caller then tries the same texts later.
        """
        settings = self.config.embeddings
        if self.provider is None:
            raise AIUnavailableError("No model for vectors is set up.")
        if len(texts) > settings.texts_per_call:
            raise ValueError(f"at most {settings.texts_per_call} texts at once")
        clean = [redact(text)[: settings.characters] for text in texts]
        tokens = sum(count(text) for text in clean)
        hold = await self.quotas.hold(self.model, tokens, 0, self.now())
        if isinstance(hold, Blocked):
            raise AIUnavailableError("The free amount for vectors is used up for now.", again_at=hold.until)
        started = time.monotonic()
        try:
            longest = self.config.providers[self.model.provider].timeout
            async with asyncio.timeout(longest if seconds is None else min(seconds, longest)):
                reply = await self.provider.embed(self.model, clean)
            if any(len(vector) != settings.dimensions for vector in reply.vectors):
                raise ProviderError("refused")
        except (ProviderError, TimeoutError) as caught:
            error = caught if isinstance(caught, ProviderError) else ProviderError("slow")
            await self.quotas.failed(hold, error, self.now())
            log.info("ai call", model=self.name, status=error.problem, texts=len(texts))
            raise AIUnavailableError("The service that makes vectors is not answering right now.") from None
        await self.quotas.settle(hold, tokens if reply.input_tokens is None else reply.input_tokens, 0)
        log.info("ai call", model=self.name, status="answered", texts=len(texts), ms=_ms(started))
        return reply.vectors


def _ms(started: float) -> int:
    return round(1000 * (time.monotonic() - started))
