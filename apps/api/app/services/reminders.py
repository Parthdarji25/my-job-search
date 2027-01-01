import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.paging import decode_cursor, encode_cursor
from app.models import Task
from app.repositories.tasks import TaskRepository
from app.schemas.tasks import TaskCreate, TaskUpdate


class ReminderService:
    """Owns tasks and follow-ups."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.tasks = db, TaskRepository(db)

    async def create_task(self, user_id: uuid.UUID, data: TaskCreate) -> Task:
        """Add a task. Raises NotFoundError when the linked application is not the user's."""
        if data.application_id and not await self.tasks.owns_application(user_id, data.application_id):
            raise NotFoundError("That application was not found.")
        task = await self.tasks.create(user_id, data.model_dump())
        await self.db.commit()
        return task

    async def list_tasks(
        self, user_id: uuid.UUID, *, done: bool | None, application_id: uuid.UUID | None, cursor: str | None, limit: int
    ) -> tuple[list[Task], str | None]:
        """List the user's tasks, newest first, with the cursor of the next page.

        Raises InvalidInputError for a damaged cursor.
        """
        rows = await self.tasks.page(
            user_id, done=done, application_id=application_id, after=decode_cursor(cursor), limit=limit + 1
        )
        more = len(rows) > limit
        rows = rows[:limit]
        return rows, encode_cursor(rows[-1].created_at, rows[-1].id) if more else None

    async def get_task(self, user_id: uuid.UUID, task_id: uuid.UUID) -> Task:
        """Return one task. Raises NotFoundError when it is missing or belongs to someone else."""
        task = await self.tasks.get(user_id, task_id)
        if task is None:
            raise NotFoundError("That task was not found.")
        return task

    async def update_task(self, user_id: uuid.UUID, task_id: uuid.UUID, data: TaskUpdate) -> Task:
        """Change only the fields that were sent. Completing a task twice keeps the first completion time.

        Raises NotFoundError when the task is missing or belongs to someone else.
        """
        task = await self.get_task(user_id, task_id)
        values = data.model_dump(exclude_unset=True)
        if "done" in values:
            values["done_at"] = (task.done_at or datetime.now(UTC)) if values.pop("done") else None
        updated = await self.tasks.update(user_id, task_id, values)
        if updated is None:
            raise NotFoundError("That task was not found.")
        await self.db.commit()
        return updated

    async def delete_task(self, user_id: uuid.UUID, task_id: uuid.UUID) -> None:
        """Delete one task. Raises NotFoundError when it is missing or belongs to someone else."""
        if not await self.tasks.delete(user_id, task_id):
            raise NotFoundError("That task was not found.")
        await self.db.commit()
