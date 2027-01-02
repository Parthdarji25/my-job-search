import uuid
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.calendar import CalendarEntry, write_calendar
from app.core.errors import NotFoundError
from app.core.paging import cut_page, decode_cursor
from app.core.security import hash_token, new_token
from app.models import Interview, Task
from app.repositories.account import ProfileRepository, ReminderRepository
from app.repositories.applications import ApplicationRepository
from app.repositories.tasks import TaskRepository
from app.schemas.account import Checklist, Home, HomeItem
from app.schemas.tasks import TaskCreate, TaskUpdate

STALE_DAYS = 14
ROUND_NAMES = {
    "hr": "HR",
    "technical": "Technical",
    "coding": "Coding",
    "system_design": "System design",
    "managerial": "Managerial",
    "other": "Interview",
}


def round_title(interview: Interview) -> str:
    name = ROUND_NAMES[interview.kind]
    return name if name == "Interview" else f"{name} interview"


class ReminderService:
    """Owns tasks, follow-ups, the Home page and the calendar feed."""

    def __init__(self, db: AsyncSession) -> None:
        self.db, self.tasks = db, TaskRepository(db)
        self.due, self.profiles = ReminderRepository(db), ProfileRepository(db)
        self.applications = ApplicationRepository(db)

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
        return cut_page(rows, limit)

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

    async def home(self, user_id: uuid.UUID) -> Home:
        """Collect what needs attention today, in the user's timezone.

        Everything is worked out when asked, so a reminder that fell due while the server slept appears once.
        """
        now = datetime.now(UTC)
        profile = await self.profiles.get(user_id)
        zone = ZoneInfo(profile.timezone if profile else "UTC")
        tomorrow = datetime.combine(now.astimezone(zone).date() + timedelta(days=1), time.min, zone)

        due = [
            HomeItem(
                kind="task",
                id=task.id,
                application_id=task.application_id,
                title=task.title,
                company=application.company if application else None,
                at=task.due_at,
                overdue=bool(task.due_at and task.due_at < now),
            )
            for task, application in await self.due.tasks_due(user_id, tomorrow)
        ]
        due += [
            HomeItem(
                kind="follow_up",
                id=a.id,
                application_id=a.id,
                title=a.title,
                company=a.company,
                at=a.next_follow_up_at,
                overdue=bool(a.next_follow_up_at and a.next_follow_up_at < now),
            )
            for a in await self.due.follow_ups(user_id, tomorrow)
        ]
        rounds = await self.due.interviews(user_id, now, now + timedelta(days=14))
        counts = await self.applications.counts(user_id)
        return Home(
            due=sorted(due, key=lambda item: item.at or now),
            interviews=[
                HomeItem(
                    kind="interview",
                    id=i.id,
                    application_id=a.id,
                    title=f"{round_title(i)}: {a.title}",
                    company=a.company,
                    at=i.starts_at,
                )
                for i, a in rounds
            ],
            add_questions=[
                HomeItem(
                    kind="add_questions",
                    id=i.id,
                    application_id=a.id,
                    title=f"{round_title(i)}: {a.title}",
                    company=a.company,
                    at=i.starts_at,
                )
                for i, a in await self.due.without_questions(user_id, now)
            ],
            stale=[
                HomeItem(
                    kind="stale",
                    id=a.id,
                    application_id=a.id,
                    title=a.title,
                    company=a.company,
                    at=a.stage_changed_at,
                )
                for a in await self.due.stale(user_id, now - timedelta(days=STALE_DAYS))
            ],
            counts=counts,
            checklist=Checklist(
                target_role=bool(profile and profile.target_roles),
                first_application=any(counts.values()),
                resume=await self.due.has_resume(user_id),
            ),
            setup_done=bool(profile and profile.setup_done_at),
        )

    async def count_due(self) -> tuple[int, int]:
        """Count what is due now for everyone, and for how many people. Reads no text that a user wrote."""
        return await self.due.totals(datetime.now(UTC))

    async def calendar_enabled(self, user_id: uuid.UUID) -> bool:
        """Say whether the user has a working calendar link."""
        profile = await self.profiles.get(user_id)
        return bool(profile and profile.calendar_token_hash)

    async def new_calendar_token(self, user_id: uuid.UUID) -> str:
        """Create the private link's token. Any earlier link stops working. Only the hash is stored."""
        token = new_token()
        await self.profiles.update(user_id, {"calendar_token_hash": hash_token(token)})
        await self.db.commit()
        return token

    async def revoke_calendar(self, user_id: uuid.UUID) -> None:
        """Make the calendar link stop working."""
        await self.profiles.update(user_id, {"calendar_token_hash": None})
        await self.db.commit()

    async def calendar(self, token: str, name: str) -> str:
        """Write the feed for a private link: 30 days back and 180 ahead. The calendar app shows the given name.

        Raises NotFoundError for a bad link.
        """
        profile = await self.profiles.by_calendar_token(hash_token(token))
        if profile is None:
            raise NotFoundError("This calendar link is no longer valid.")
        now = datetime.now(UTC)
        start, end = now - timedelta(days=30), now + timedelta(days=180)
        entries = [
            CalendarEntry(f"interview-{i.id}", f"{round_title(i)}: {a.title}, {a.company}", i.starts_at, i.ends_at)
            for i, a in await self.due.interviews(profile.user_id, start, end)
            if i.starts_at
        ]
        entries += [
            CalendarEntry(f"task-{t.id}", t.title, t.due_at, None, a.company if a else "")
            for t, a in await self.due.tasks_due(profile.user_id, end, start)
            if t.due_at
        ]
        entries += [
            CalendarEntry(f"follow-up-{a.id}", f"Follow up: {a.title}, {a.company}", a.next_follow_up_at, None)
            for a in await self.due.follow_ups(profile.user_id, end, start)
            if a.next_follow_up_at
        ]
        return write_calendar(name, entries, now)
