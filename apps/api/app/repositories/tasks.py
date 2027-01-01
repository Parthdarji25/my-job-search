import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import delete, func, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Task


class TaskRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def owns_application(self, user_id: uuid.UUID, application_id: uuid.UUID) -> bool:
        query = select(Application.id).where(
            Application.id == application_id, Application.user_id == user_id, Application.deleted_at.is_(None)
        )
        return await self.db.scalar(query) is not None

    async def create(self, user_id: uuid.UUID, values: dict[str, Any]) -> Task:
        task = Task(user_id=user_id, **values)
        self.db.add(task)
        await self.db.flush()
        await self.db.refresh(task)
        return task

    # region: owned-query
    async def get(self, user_id: uuid.UUID, task_id: uuid.UUID) -> Task | None:
        return await self.db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user_id))

    # endregion: owned-query

    async def page(
        self,
        user_id: uuid.UUID,
        *,
        done: bool | None,
        application_id: uuid.UUID | None,
        after: tuple[datetime, uuid.UUID] | None,
        limit: int,
    ) -> list[Task]:
        query = select(Task).where(Task.user_id == user_id).order_by(Task.created_at.desc(), Task.id.desc())
        if done is not None:
            query = query.where(Task.done_at.is_not(None) if done else Task.done_at.is_(None))
        if application_id is not None:
            query = query.where(Task.application_id == application_id)
        if after is not None:
            query = query.where(tuple_(Task.created_at, Task.id) < after)
        return list(await self.db.scalars(query.limit(limit)))

    async def update(self, user_id: uuid.UUID, task_id: uuid.UUID, values: dict[str, Any]) -> Task | None:
        query = (
            update(Task)
            .where(Task.id == task_id, Task.user_id == user_id)
            .values(**values, updated_at=func.now())
            .returning(Task)
            .execution_options(populate_existing=True)
        )
        return await self.db.scalar(query)

    async def delete(self, user_id: uuid.UUID, task_id: uuid.UUID) -> bool:
        query = delete(Task).where(Task.id == task_id, Task.user_id == user_id).returning(Task.id)
        return await self.db.scalar(query) is not None
