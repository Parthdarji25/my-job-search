import uuid
from datetime import datetime, timedelta
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import LargeBinary, delete, exists, func, select, union_all, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Base, Company, Interview, InterviewQuestion, Job, Profile, ResumeVersion, Task, User

HIDDEN_COLUMNS = {"token_hash", "calendar_token_hash", "request_hash"}
# Files are downloaded on their own, and the numbers of a vector mean nothing to a person.
HIDDEN_TYPES = (LargeBinary, Vector)


class ProfileRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, user_id: uuid.UUID) -> Profile | None:
        return await self.db.get(Profile, user_id)

    async def update(self, user_id: uuid.UUID, values: dict[str, Any]) -> Profile | None:
        return await self.db.scalar(
            update(Profile)
            .where(Profile.user_id == user_id)
            .values(**values, updated_at=func.now())
            .returning(Profile)
            .execution_options(populate_existing=True)
        )

    async def by_calendar_token(self, token_hash: bytes) -> Profile | None:
        return await self.db.scalar(select(Profile).where(Profile.calendar_token_hash == token_hash))


class ReminderRepository:
    """Reads what is due. Nothing is stored as 'sent', so a sleeping server cannot miss or repeat a reminder."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def tasks_due(
        self, user_id: uuid.UUID, before: datetime, after: datetime | None = None
    ) -> list[tuple[Task, Application | None]]:
        query = (
            select(Task, Application)
            .outerjoin(Application, Application.id == Task.application_id)
            .where(
                Task.user_id == user_id,
                Task.done_at.is_(None),
                Task.due_at < before,
                Application.deleted_at.is_(None),
            )
            .order_by(Task.due_at, Task.id)
            .limit(200)
        )
        if after:
            query = query.where(Task.due_at >= after)
        return [(r[0], r[1]) for r in await self.db.execute(query)]

    async def follow_ups(
        self, user_id: uuid.UUID, before: datetime, after: datetime | None = None
    ) -> list[Application]:
        query = (
            select(Application)
            .where(
                Application.user_id == user_id,
                Application.deleted_at.is_(None),
                Application.next_follow_up_at < before,
            )
            .order_by(Application.next_follow_up_at, Application.id)
            .limit(200)
        )
        if after:
            query = query.where(Application.next_follow_up_at >= after)
        return list(await self.db.scalars(query))

    async def totals(self, now: datetime) -> tuple[int, int]:
        """How many tasks and follow-ups are due for everyone, and for how many people."""
        tasks = (
            select(Task.user_id)
            .outerjoin(Application, Application.id == Task.application_id)
            .where(Task.done_at.is_(None), Task.due_at <= now, Application.deleted_at.is_(None))
        )
        follow_ups = select(Application.user_id).where(
            Application.deleted_at.is_(None), Application.next_follow_up_at <= now
        )
        due = union_all(tasks, follow_ups).subquery()
        row = (await self.db.execute(select(func.count(), func.count(due.c.user_id.distinct())))).one()
        return row[0], row[1]

    async def interviews(
        self, user_id: uuid.UUID, after: datetime, before: datetime
    ) -> list[tuple[Interview, Application]]:
        query = (
            select(Interview, Application)
            .join(Application, Application.id == Interview.application_id)
            .where(
                Interview.user_id == user_id,
                Interview.deleted_at.is_(None),
                Application.deleted_at.is_(None),
                Interview.result != "cancelled",
                Interview.starts_at >= after,
                Interview.starts_at < before,
            )
            .order_by(Interview.starts_at, Interview.id)
            .limit(200)
        )
        return [(r[0], r[1]) for r in await self.db.execute(query)]

    async def without_questions(self, user_id: uuid.UUID, now: datetime) -> list[tuple[Interview, Application]]:
        """Rounds that ended in the last 14 days and have no questions yet."""
        ended = func.coalesce(Interview.ends_at, Interview.starts_at + timedelta(hours=1))
        recorded = exists().where(
            InterviewQuestion.interview_id == Interview.id, InterviewQuestion.deleted_at.is_(None)
        )
        query = (
            select(Interview, Application)
            .join(Application, Application.id == Interview.application_id)
            .where(
                Interview.user_id == user_id,
                Interview.deleted_at.is_(None),
                Application.deleted_at.is_(None),
                Interview.result != "cancelled",
                ended <= now,
                ended > now - timedelta(days=14),
                ~recorded,
            )
            .order_by(Interview.starts_at.desc(), Interview.id)
            .limit(10)
        )
        return [(r[0], r[1]) for r in await self.db.execute(query)]

    async def stale(self, user_id: uuid.UUID, before: datetime) -> list[Application]:
        query = (
            select(Application)
            .where(
                Application.user_id == user_id,
                Application.deleted_at.is_(None),
                Application.stage.in_(("applied", "screening", "interview")),
                Application.stage_changed_at <= before,
            )
            .order_by(Application.stage_changed_at, Application.id)
            .limit(10)
        )
        return list(await self.db.scalars(query))

    async def has_resume(self, user_id: uuid.UUID) -> bool:
        return bool(await self.db.scalar(select(exists().where(ResumeVersion.user_id == user_id))))


class AccountRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def export(self, user_id: uuid.UUID) -> dict[str, list[dict[str, Any]]]:
        """Every row the user owns, oldest first. Found from the schema, so a new table cannot be forgotten."""
        found: dict[str, list[dict[str, Any]]] = {}
        for table in Base.metadata.sorted_tables:
            owner = User.__table__.c.id if table.name == "users" else table.c.get("user_id")
            if table.name == "jobs":
                owner = Job.__table__.c.owner_user_id
            if owner is None:
                continue
            columns = [
                c
                for c in table.columns
                if c.name not in HIDDEN_COLUMNS and not isinstance(c.type, HIDDEN_TYPES) and c.computed is None
            ]
            order = [table.c.created_at, *table.primary_key] if "created_at" in table.c else list(table.primary_key)
            rows = await self.db.execute(select(*columns).where(owner == user_id).order_by(*order))
            found[table.name] = [dict(r) for r in rows.mappings()]
        return found

    async def delete_user(self, user_id: uuid.UUID) -> bool:
        """Foreign keys remove everything the user owns. Company names only this user typed have no owner column."""
        typed = select(Job.company_id).where(Job.owner_user_id == user_id)
        companies = list(await self.db.scalars(typed.distinct()))
        gone = await self.db.scalar(delete(User).where(User.id == user_id).returning(User.id))
        used = exists().where(Job.company_id == Company.id)
        await self.db.execute(delete(Company).where(Company.id.in_(companies), ~used))
        return gone is not None
