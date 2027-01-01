"""Counts what each model used, in Postgres, so a restart does not reset the counters."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.config import AIConfig, Model
from app.ai.providers.base import ProviderError
from app.repositories.ai import QuotaRepository

# Cloudflare's daily Neurons are one amount for all models, split so that text can never use up what vectors need.
TEXT_POOL, VECTOR_POOL = "text", "embeddings"
SHORT_PAUSE = timedelta(minutes=1)


def minute(now: datetime) -> datetime:
    return now.replace(second=0, microsecond=0)


def day(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def tomorrow(now: datetime) -> datetime:
    """Free amounts start again at 00:00 UTC."""
    return day(now) + timedelta(days=1)


@dataclass(frozen=True)
class Hold:
    """An amount set aside before a call, so two calls at once cannot both take the last of it."""

    model: Model
    pool: str | None
    at: datetime
    input_tokens: int
    tokens: int
    neurons: int


@dataclass(frozen=True)
class Blocked:
    """Why a model cannot be used now, and from when it can."""

    until: datetime


@dataclass(frozen=True)
class ModelState:
    """What one model used today. Neurons are shared by all text models of a provider."""

    model: Model
    paused_until: datetime | None
    requests: int
    tokens: int
    neurons: int
    neurons_limit: int | None

    @property
    def used_up(self) -> bool:
        limits = self.model.limits
        pairs = [
            (self.requests, limits.requests_per_day),
            (self.tokens, limits.tokens_per_day),
            (self.neurons, self.neurons_limit),
        ]
        return any(limit is not None and used >= limit for used, limit in pairs)


class Quotas:
    """Counters and pauses. Every method is one short transaction."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession], config: AIConfig) -> None:
        self.sessions, self.config = sessions, config

    async def hold(self, model: Model, input_tokens: int, output_tokens: int, now: datetime) -> Hold | Blocked:
        """Set aside one request with these tokens, or say from when that is possible."""
        vectors = model is self.config.models[self.config.embeddings.model]
        pool = self._pool(model, vectors=vectors)
        tokens, neurons = input_tokens + output_tokens, model.neurons(input_tokens, output_tokens)
        limits = model.limits
        async with self.sessions() as db:
            repo = QuotaRepository(db)
            if until := await repo.paused([model.provider, model.name], now):
                return Blocked(until)
            use = {"requests": 1, "tokens": tokens, "neurons": neurons}
            steps = [
                (
                    model.id,
                    "minute",
                    minute(now),
                    {"requests": limits.requests_per_minute, "tokens": limits.tokens_per_minute},
                    minute(now) + timedelta(minutes=1),
                ),
                (
                    model.id,
                    "day",
                    day(now),
                    {"requests": limits.requests_per_day, "tokens": limits.tokens_per_day},
                    tomorrow(now),
                ),
            ]
            if pool:
                steps.append((pool, "day", day(now), {"neurons": self.pool_size(model.provider, pool)}, tomorrow(now)))
            for name, period, start, most, again in steps:
                if not await repo.take(model.provider, name, period, start, use, most):
                    await db.rollback()
                    return Blocked(again)
            await db.commit()
        return Hold(model, pool, now, input_tokens=input_tokens, tokens=tokens, neurons=neurons)

    async def settle(self, hold: Hold, input_tokens: int, output_tokens: int) -> None:
        """Replace the guess by what the provider reported, and end its row of failures."""
        neurons = hold.model.neurons(input_tokens, output_tokens)
        change = {"tokens": input_tokens + output_tokens - hold.tokens, "neurons": neurons - hold.neurons}
        async with self.sessions.begin() as db:
            await self._correct(QuotaRepository(db), hold, change)
            await QuotaRepository(db).answered(hold.model.provider)

    async def failed(self, hold: Hold, error: ProviderError, now: datetime) -> None:
        """Count a failure. A model that is used up is skipped until the provider says it works again."""
        async with self.sessions.begin() as db:
            repo = QuotaRepository(db)
            if error.problem != "slow":
                # A provider that answered with an error did no work. After a timeout nobody knows.
                await self._correct(repo, hold, {"tokens": -hold.tokens, "neurons": -hold.neurons})
            if error.problem == "unfit":
                return
            pauses = self.config.pauses
            await repo.failed(hold.model.provider, pauses.failures, now + timedelta(minutes=pauses.minutes))
            if error.problem == "limit":
                wait = timedelta(seconds=error.retry_after) if error.retry_after is not None else SHORT_PAUSE
                until = tomorrow(now) if error.until_tomorrow else now + wait
                # Cloudflare's daily amount covers all its models, so all of them stop.
                await repo.pause(hold.model.provider if error.until_tomorrow else hold.model.name, until)

    async def report(self, now: datetime) -> list[ModelState]:
        """What every model used today and in this minute, and which ones are paused."""
        async with self.sessions() as db:
            repo = QuotaRepository(db)
            states = await repo.states()
            used = {(u.provider, u.model, u.period): u for u in await repo.usage([minute(now), day(now)])}
        found = []
        for model in self.config.models.values():
            paused = [
                state.skip_until
                for name in (model.provider, model.name)
                if (state := states.get(name)) and state.skip_until and state.skip_until > now
            ]
            today = used.get((model.provider, model.id, "day"))
            pool = self._pool(model, vectors=model is self.config.models[self.config.embeddings.model])
            pooled = used.get((model.provider, pool, "day")) if pool else None
            found.append(
                ModelState(
                    model=model,
                    paused_until=max(paused, default=None),
                    requests=today.requests if today else 0,
                    tokens=today.tokens if today else 0,
                    neurons=pooled.neurons if pooled else 0,
                    neurons_limit=self.pool_size(model.provider, pool) if pool else None,
                )
            )
        return found

    def pool_size(self, provider: str, pool: str) -> int | None:
        """Neurons a day for text or for vectors."""
        settings = self.config.providers[provider]
        if settings.neurons_per_day is None:
            return None
        kept = settings.neurons_for_embeddings
        return kept if pool == VECTOR_POOL else settings.neurons_per_day - kept

    def _pool(self, model: Model, *, vectors: bool) -> str | None:
        if self.config.providers[model.provider].neurons_per_day is None:
            return None
        return VECTOR_POOL if vectors else TEXT_POOL

    async def _correct(self, repo: QuotaRepository, hold: Hold, change: dict[str, int]) -> None:
        provider = hold.model.provider
        await repo.correct(provider, hold.model.id, "minute", minute(hold.at), change)
        await repo.correct(provider, hold.model.id, "day", day(hold.at), change)
        if hold.pool:
            await repo.correct(provider, hold.pool, "day", day(hold.at), change)


def utc_now() -> datetime:
    return datetime.now(UTC)
