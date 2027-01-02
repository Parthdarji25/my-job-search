"""The share of the free AI amount that each person gets per day."""

import uuid
from datetime import UTC, datetime, time, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import RateLimitedError
from app.repositories.ai import AllowanceRepository


class AIAllowanceError(RateLimitedError):
    """The person used their share for today."""

    code = "ai_allowance"

    def __init__(self, limit: int, again_at: datetime) -> None:
        seconds = max(1, round((again_at - datetime.now(UTC)).total_seconds()))
        super().__init__(f"You have used your {limit} AI runs for today.", retry_after=seconds)
        self.fields = {"again_at": again_at.isoformat()}


def next_day(now: datetime) -> datetime:
    """Allowances start again at 00:00 UTC, like the free amounts of the providers."""
    return datetime.combine(now.astimezone(UTC).date() + timedelta(days=1), time.min, UTC)


async def take_run(db: AsyncSession, user_id: uuid.UUID, limit: int) -> datetime:
    """Use one run of today. Returns the time it was taken at. The caller commits. Raises AIAllowanceError."""
    now = datetime.now(UTC)
    if not await AllowanceRepository(db).take(user_id, now.date(), limit):
        raise AIAllowanceError(limit, next_day(now))
    return now


async def give_back(db: AsyncSession, user_id: uuid.UUID, taken_at: datetime) -> None:
    """Undo `take_run` when no model answered. The caller commits."""
    await AllowanceRepository(db).give_back(user_id, taken_at.astimezone(UTC).date())
