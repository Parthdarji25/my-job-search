import uuid
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import IdempotencyKey


class IdempotencyRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def claim(self, user_id: uuid.UUID, scope: str, key: str, request_hash: str) -> IdempotencyKey | None:
        """Claim a key and return None, or return the earlier claim.

        A second request with the same key waits here until the first one commits or rolls back.
        """
        made = await self.db.scalar(
            insert(IdempotencyKey)
            .values(id=uuid.uuid4(), user_id=user_id, scope=scope, key=key, request_hash=request_hash)
            .on_conflict_do_nothing(index_elements=["user_id", "scope", "key"])
            .returning(IdempotencyKey.id)
        )
        if made is not None:
            return None
        return await self.db.scalar(
            select(IdempotencyKey).where(
                IdempotencyKey.user_id == user_id, IdempotencyKey.scope == scope, IdempotencyKey.key == key
            )
        )

    async def finish(self, user_id: uuid.UUID, scope: str, key: str, resource_id: uuid.UUID) -> None:
        await self.db.execute(
            update(IdempotencyKey)
            .where(IdempotencyKey.user_id == user_id, IdempotencyKey.scope == scope, IdempotencyKey.key == key)
            .values(resource_id=resource_id)
        )

    async def delete_old(self, before: datetime) -> int:
        old = delete(IdempotencyKey).where(IdempotencyKey.created_at < before).returning(IdempotencyKey.id)
        return len((await self.db.scalars(old)).all())
