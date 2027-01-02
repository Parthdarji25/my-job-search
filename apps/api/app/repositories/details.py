import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Contact, Note


class DetailRepository[T: (Note, Contact)]:
    """Notes or contacts of one application."""

    def __init__(self, db: AsyncSession, model: type[T]) -> None:
        self.db = db
        self.model: type[T] = model

    def _visible(self, user_id: uuid.UUID) -> Any:
        return select(Application.id).where(Application.user_id == user_id, Application.deleted_at.is_(None))

    async def create(self, user_id: uuid.UUID, application_id: uuid.UUID, values: dict[str, Any]) -> T:
        row = self.model(user_id=user_id, application_id=application_id, **values)
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return row

    async def page(
        self, user_id: uuid.UUID, application_id: uuid.UUID, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[T]:
        model = self.model
        # region: page
        query = (
            select(model)
            .where(model.user_id == user_id, model.application_id == application_id)
            .order_by(model.created_at.desc(), model.id.desc())
            .limit(limit)
        )
        if after is not None:
            query = query.where(tuple_(model.created_at, model.id) < after)
        # endregion: page
        return list(await self.db.scalars(query))

    async def update(self, user_id: uuid.UUID, row_id: uuid.UUID, values: dict[str, Any]) -> T | None:
        model = self.model
        return await self.db.scalar(
            update(model)
            .where(model.id == row_id, model.user_id == user_id, model.application_id.in_(self._visible(user_id)))
            .values(**values, updated_at=func.now())
            .returning(model)
            .execution_options(populate_existing=True, synchronize_session=False)
        )

    async def delete(self, user_id: uuid.UUID, row_id: uuid.UUID) -> bool:
        model = self.model
        query = (
            delete(model)
            .where(model.id == row_id, model.user_id == user_id, model.application_id.in_(self._visible(user_id)))
            .returning(model.id)
            .execution_options(synchronize_session=False)
        )
        return await self.db.scalar(query) is not None
