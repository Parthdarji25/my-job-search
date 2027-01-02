import uuid
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any

from sqlalchemy import and_, case, delete, func, select, true, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AICache, AIProviderState, AIUsage, AIUserUsage


class QuotaRepository:
    """Counters and pauses of the AI providers."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def paused(self, names: Sequence[str], now: datetime) -> datetime | None:
        """When the last of these pauses ends, or None when nothing is paused."""
        found: datetime | None = await self.db.scalar(
            select(func.max(AIProviderState.skip_until)).where(
                AIProviderState.name.in_(names), AIProviderState.skip_until > now
            )
        )
        return found

    # region: take
    async def take(
        self, provider: str, model: str, period: str, start: datetime, use: dict[str, int], most: dict[str, int | None]
    ) -> bool:
        """Add to a counter in one step, unless that would pass a limit. Returns whether it was added."""
        if any(limit is not None and use[name] > limit for name, limit in most.items()):
            return False
        statement = insert(AIUsage).values(
            id=uuid.uuid4(), provider=provider, model=model, period=period, window_start=start, **use
        )
        added = {name: getattr(AIUsage, name) + amount for name, amount in use.items()}
        room = and_(true(), *(added[name] <= limit for name, limit in most.items() if limit is not None))
        taken = await self.db.execute(
            statement.on_conflict_do_update(
                index_elements=["provider", "model", "window_start", "period"], set_=added, where=room
            ).returning(AIUsage.id)
        )
        return taken.first() is not None

    # endregion: take

    async def correct(self, provider: str, model: str, period: str, start: datetime, change: dict[str, int]) -> None:
        """Replace a guess by what was really used."""
        await self.db.execute(
            update(AIUsage)
            .where(
                AIUsage.provider == provider,
                AIUsage.model == model,
                AIUsage.period == period,
                AIUsage.window_start == start,
            )
            .values({name: func.greatest(0, getattr(AIUsage, name) + amount) for name, amount in change.items()})
        )

    async def failed(self, name: str, most: int, until: datetime) -> None:
        """Count a failure, and pause the provider when there were too many in a row."""
        statement = insert(AIProviderState).values(
            name=name, failures_in_row=1, skip_until=until if most <= 1 else None
        )
        count = AIProviderState.failures_in_row + 1
        await self.db.execute(
            statement.on_conflict_do_update(
                index_elements=["name"],
                set_={
                    "failures_in_row": count,
                    "skip_until": case((count >= most, until), else_=AIProviderState.skip_until),
                },
            )
        )

    async def answered(self, name: str) -> None:
        """A good answer ends the row of failures."""
        await self.db.execute(
            update(AIProviderState)
            .where(AIProviderState.name == name, AIProviderState.failures_in_row > 0)
            .values(failures_in_row=0, skip_until=None)
        )

    async def pause(self, name: str, until: datetime) -> None:
        """Skip a provider or one of its models until this moment."""
        statement = insert(AIProviderState).values(name=name, failures_in_row=0, skip_until=until)
        await self.db.execute(
            statement.on_conflict_do_update(index_elements=["name"], set_={"skip_until": statement.excluded.skip_until})
        )

    async def states(self) -> dict[str, AIProviderState]:
        return {state.name: state for state in await self.db.scalars(select(AIProviderState))}

    async def usage(self, starts: Sequence[datetime]) -> list[AIUsage]:
        """The counters of these windows."""
        return list(await self.db.scalars(select(AIUsage).where(AIUsage.window_start.in_(starts))))


class AllowanceRepository:
    """How many AI runs each person used today."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def take(self, user_id: uuid.UUID, day: date, most: int) -> bool:
        """Use one run, unless the day's allowance is used up."""
        if most < 1:
            return False
        statement = insert(AIUserUsage).values(id=uuid.uuid4(), user_id=user_id, day=day, runs=1)
        taken = await self.db.execute(
            statement.on_conflict_do_update(
                index_elements=["user_id", "day"], set_={"runs": AIUserUsage.runs + 1}, where=AIUserUsage.runs < most
            ).returning(AIUserUsage.id)
        )
        return taken.first() is not None

    async def give_back(self, user_id: uuid.UUID, day: date) -> None:
        """A run that got no answer does not count."""
        await self.db.execute(
            update(AIUserUsage)
            .where(AIUserUsage.user_id == user_id, AIUserUsage.day == day, AIUserUsage.runs > 0)
            .values(runs=AIUserUsage.runs - 1)
        )

    async def used(self, user_id: uuid.UUID, day: date) -> int:
        return (
            await self.db.scalar(select(AIUserUsage.runs).where(AIUserUsage.user_id == user_id, AIUserUsage.day == day))
        ) or 0


class CacheRepository:
    """Earlier answers by input hash."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, key: str, since: datetime) -> AICache | None:
        found: AICache | None = await self.db.scalar(
            select(AICache).where(AICache.key == key, AICache.created_at > since)
        )
        return found

    async def put(self, key: str, user_id: uuid.UUID | None, task: str, model: str, value: dict[str, Any]) -> None:
        statement = insert(AICache).values(key=key, user_id=user_id, task=task, model=model, value=value)
        new = {name: statement.excluded[name] for name in ("model", "value")}
        await self.db.execute(
            statement.on_conflict_do_update(index_elements=["key"], set_={**new, "created_at": func.now()})
        )


class AICleanupRepository:
    """Removes counters and answers that nobody needs any more."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def delete_old_counters(self, before: datetime) -> int:
        usage = await self.db.scalars(delete(AIUsage).where(AIUsage.window_start < before).returning(AIUsage.id))
        people = await self.db.scalars(
            delete(AIUserUsage).where(AIUserUsage.day < before.date()).returning(AIUserUsage.id)
        )
        return len(usage.all()) + len(people.all())

    async def delete_old_answers(self, before: datetime) -> int:
        gone = await self.db.scalars(delete(AICache).where(AICache.created_at < before).returning(AICache.key))
        return len(gone.all())
