"""Keeps answers by input hash, so the same question uses the free amount once."""

import hashlib
import json
import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.repositories.ai import CacheRepository


def cache_key(**parts: Any) -> str:
    """A hash of everything that decides the answer. The person is part of it, so nobody gets another's answer."""
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


class Cache:
    def __init__(self, sessions: async_sessionmaker[AsyncSession], days: int) -> None:
        self.sessions, self.age = sessions, timedelta(days=days)

    async def get(self, key: str, now: datetime) -> tuple[str, dict[str, Any]] | None:
        """The model and its answer, when it is recent enough."""
        async with self.sessions() as db:
            found = await CacheRepository(db).get(key, now - self.age)
            return (found.model, found.value) if found else None

    async def put(self, key: str, user_id: uuid.UUID | None, task: str, model: str, value: dict[str, Any]) -> None:
        """Keep an answer. With a user it is deleted together with the account."""
        async with self.sessions.begin() as db:
            await CacheRepository(db).put(key, user_id, task, model, value)
