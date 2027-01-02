import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Row, and_, case, func, literal, or_, select, true, tuple_, union_all, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import (
    Application,
    ApplicationEvent,
    Company,
    Interview,
    InterviewQuestion,
    Job,
    Note,
    Profile,
    Task,
)
from app.models.tracker import STAGES

FAR_FUTURE = datetime(9999, 1, 1, tzinfo=UTC)
WAITING = ("applied", "screening", "interview")


def sort_column(name: str) -> ColumnElement[Any]:
    """A never-null expression for each sortable column, so cursors stay exact."""
    columns: dict[str, ColumnElement[Any]] = {
        "updated_at": Application.updated_at.expression,
        "stage_changed_at": Application.stage_changed_at.expression,
        "applied_at": func.coalesce(Application.applied_at, date(1, 1, 1)),
        "company": func.lower(Application.company),
        "title": func.lower(Application.title),
        "source": func.lower(func.coalesce(Application.source, "")),
        "stage": case({s: n for n, s in enumerate(STAGES)}, value=Application.stage),
        "position": Application.position.expression,
        "applied_via": func.lower(func.coalesce(Application.applied_via, "")),
        "location": func.lower(func.coalesce(Application.location, "")),
    }
    return columns[name]


class ApplicationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def lock(self, name: str) -> None:
        """Wait until no other transaction holds this name. Released when the transaction ends."""
        await self.db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(name, 0))))

    async def timezone(self, user_id: uuid.UUID) -> str:
        return await self.db.scalar(select(Profile.timezone).where(Profile.user_id == user_id)) or "UTC"

    async def listing_closed(self, job_id: uuid.UUID | None) -> bool:
        closed = select(Job.closed_at.is_not(None)).where(Job.id == job_id)
        return bool(job_id and await self.db.scalar(closed))

    async def posted_at(self, job_id: uuid.UUID | None) -> datetime | None:
        return await self.db.scalar(select(Job.posted_at).where(Job.id == job_id)) if job_id else None

    async def add_manual_job(self, user_id: uuid.UUID, company_key: str, values: dict[str, Any]) -> uuid.UUID:
        company = values.pop("company")
        company_id = await self.db.scalar(
            insert(Company)
            .values(id=uuid.uuid4(), name=company, normalized_name=company_key)
            .on_conflict_do_update(index_elements=["normalized_name"], set_={"normalized_name": company_key})
            .returning(Company.id)
        )
        job = Job(source="manual", external_id=uuid.uuid4().hex, owner_user_id=user_id, company_id=company_id, **values)
        self.db.add(job)
        await self.db.flush()
        return job.id

    async def create(self, user_id: uuid.UUID, values: dict[str, Any]) -> Application:
        application = Application(user_id=user_id, **values)
        self.db.add(application)
        await self.db.flush()
        await self.db.refresh(application)
        return application

    async def get(self, user_id: uuid.UUID, application_id: uuid.UUID, *, deleted: bool = False) -> Application | None:
        return await self.db.scalar(
            select(Application).where(
                Application.id == application_id,
                Application.user_id == user_id,
                Application.deleted_at.is_not(None) if deleted else Application.deleted_at.is_(None),
            )
        )

    async def duplicate(self, user_id: uuid.UUID, key: str, url: str | None) -> Application | None:
        same = Application.duplicate_key == key
        if url:
            same = or_(same, Application.url == url)
        return await self.db.scalar(
            select(Application)
            .where(Application.user_id == user_id, Application.deleted_at.is_(None), same)
            .order_by(Application.created_at)
            .limit(1)
        )

    # region: version-check
    async def update(
        self, user_id: uuid.UUID, application_id: uuid.UUID, version: int, values: dict[str, Any]
    ) -> Application | None:
        """Change the row only when the version still matches."""
        return await self.db.scalar(
            update(Application)
            .where(Application.id == application_id, Application.user_id == user_id, Application.version == version)
            .values(**values, version=version + 1, updated_at=func.now())
            .returning(Application)
            .execution_options(populate_existing=True)
        )

    # endregion: version-check

    async def top_position(self, user_id: uuid.UUID, stage: str) -> float:
        lowest = await self.db.scalar(
            select(func.min(Application.position)).where(
                Application.user_id == user_id, Application.stage == stage, Application.deleted_at.is_(None)
            )
        )
        return (lowest or 0.0) - 1.0

    async def add_event(self, user_id: uuid.UUID, application_id: uuid.UUID, kind: str, **values: Any) -> None:
        self.db.add(ApplicationEvent(user_id=user_id, application_id=application_id, kind=kind, **values))
        await self.db.flush()

    async def events(
        self,
        user_id: uuid.UUID,
        application_id: uuid.UUID,
        limit: int,
        after: tuple[datetime, uuid.UUID] | None = None,
        kinds: tuple[str, ...] = (),
    ) -> list[ApplicationEvent]:
        query = (
            select(ApplicationEvent)
            .where(ApplicationEvent.user_id == user_id, ApplicationEvent.application_id == application_id)
            .order_by(ApplicationEvent.created_at.desc(), ApplicationEvent.id.desc())
            .limit(limit)
        )
        if after is not None:
            query = query.where(tuple_(ApplicationEvent.created_at, ApplicationEvent.id) < after)
        if kinds:
            query = query.where(ApplicationEvent.kind.in_(kinds))
        return list(await self.db.scalars(query))

    async def total(self, user_id: uuid.UUID) -> int:
        """Every row the user stores, with deleted ones, because those use space too."""
        query = select(func.count()).select_from(Application).where(Application.user_id == user_id)
        return await self.db.scalar(query) or 0

    async def duplicate_keys(self, user_id: uuid.UUID) -> set[str]:
        query = select(Application.duplicate_key).where(
            Application.user_id == user_id, Application.deleted_at.is_(None)
        )
        return set(await self.db.scalars(query))

    async def all(self, user_id: uuid.UUID) -> list[Application]:
        query = (
            select(Application)
            .where(Application.user_id == user_id, Application.deleted_at.is_(None))
            .order_by(Application.created_at.desc(), Application.id)
        )
        return list(await self.db.scalars(query))

    async def references(self, user_id: uuid.UUID) -> Sequence[Row[uuid.UUID, str, str, str, int, date | None]]:
        """The little that is needed to recognise an application in a text, latest first."""
        query = (
            select(
                Application.id,
                Application.title,
                Application.company,
                Application.stage,
                Application.version,
                Application.applied_at,
            )
            .where(Application.user_id == user_id, Application.deleted_at.is_(None))
            .order_by(Application.updated_at.desc(), Application.id)
        )
        return (await self.db.execute(query)).all()

    async def add_imported(self, user_id: uuid.UUID, rows: list[dict[str, Any]], notes: list[str]) -> None:
        """Insert many applications with their first event and note. Skips the ORM, which is slow for thousands."""
        if not rows:
            return
        made = [{"id": uuid.uuid4(), "user_id": user_id, **row} for row in rows]
        events = [
            {"user_id": user_id, "application_id": r["id"], "kind": "imported", "to_stage": r["stage"]} for r in made
        ]
        written = [
            {"user_id": user_id, "application_id": r["id"], "body": note}
            for r, note in zip(made, notes, strict=True)
            if note
        ]
        connection = await self.db.connection()
        await connection.execute(insert(Application), made)
        await connection.execute(insert(ApplicationEvent), events)
        if written:
            await connection.execute(insert(Note), written)

    async def counts(self, user_id: uuid.UUID) -> dict[str, int]:
        rows = await self.db.execute(
            select(Application.stage, func.count())
            .where(Application.user_id == user_id, Application.deleted_at.is_(None))
            .group_by(Application.stage)
        )
        found = {stage: total for stage, total in rows}
        return {stage: found.get(stage, 0) for stage in STAGES}

    async def page(
        self,
        user_id: uuid.UUID,
        *,
        filters: dict[str, Any],
        now: datetime,
        after: tuple[Any, uuid.UUID] | None,
        sort: str,
        descending: bool,
        limit: int,
    ) -> list[tuple[Any, ...]]:
        rounds = select(func.count()).where(Interview.application_id == Application.id, Interview.deleted_at.is_(None))
        questions = (
            select(func.count())
            .select_from(InterviewQuestion)
            .join(Interview, Interview.id == InterviewQuestion.interview_id)
            .where(
                Interview.application_id == Application.id,
                Interview.deleted_at.is_(None),
                InterviewQuestion.deleted_at.is_(None),
            )
        )
        own = aliased(Application)
        upcoming = union_all(
            select(Interview.starts_at.label("at"), literal("Interview").label("label"))
            .where(
                Interview.application_id == Application.id, Interview.deleted_at.is_(None), Interview.starts_at >= now
            )
            .correlate(Application),
            select(Task.due_at, Task.title)
            .where(Task.application_id == Application.id, Task.done_at.is_(None))
            .correlate(Application),
            select(own.next_follow_up_at, literal("Follow up"))
            .where(own.id == Application.id, own.next_follow_up_at.is_not(None))
            .correlate(Application),
        ).subquery("upcoming")
        step = select(upcoming).order_by(upcoming.c.at.asc().nulls_last()).limit(1).lateral("step")
        round_count = rounds.correlate(Application).scalar_subquery()
        question_count = questions.correlate(Application).scalar_subquery()
        worked_out: dict[str, ColumnElement[Any]] = {
            "rounds": round_count,
            "questions": question_count,
            # No next step sorts as the far future.
            "next_step": func.coalesce(step.c.at, FAR_FUTURE),
        }
        key = worked_out[sort] if sort in worked_out else sort_column(sort)
        query = (
            select(
                Application,
                key.label("sort_value"),
                round_count,
                question_count,
                step.c.label,
                step.c.at,
                Job.closed_at.is_not(None),
            )
            .select_from(Application)
            .outerjoin(step, true())
            .outerjoin(Job, Job.id == Application.job_id)
            .where(Application.user_id == user_id, Application.deleted_at.is_(None), *self._where(filters, now))
            .order_by(key.desc() if descending else key.asc(), Application.id.desc() if descending else Application.id)
            .limit(limit)
        )
        if after is not None:
            here = tuple_(key, Application.id)
            query = query.where(here < after if descending else here > after)
        return [tuple(row) for row in await self.db.execute(query)]

    @staticmethod
    def _where(filters: dict[str, Any], now: datetime) -> list[ColumnElement[bool]]:
        found: list[ColumnElement[bool]] = []
        if filters["stage"]:
            found.append(Application.stage.in_(filters["stage"]))
        if filters["applied_only"]:
            found.append(Application.stage != "saved")
        if filters["q"]:
            found.append(
                or_(
                    Application.title.icontains(filters["q"], autoescape=True),
                    Application.company.icontains(filters["q"], autoescape=True),
                )
            )
        if filters["company"]:
            found.append(Application.company.icontains(filters["company"], autoescape=True))
        if filters["source"]:
            found.append(func.lower(Application.source) == filters["source"].lower())
        if filters["applied_from"]:
            found.append(Application.applied_at >= filters["applied_from"])
        if filters["applied_to"]:
            found.append(Application.applied_at <= filters["applied_to"])
        if filters["no_reply_days"]:
            limit = now - timedelta(days=filters["no_reply_days"])
            found.append(and_(Application.stage.in_(WAITING), Application.stage_changed_at <= limit))
        return found
