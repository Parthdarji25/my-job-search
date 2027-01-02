import uuid
from collections.abc import Sequence
from datetime import date, datetime

from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, ApplicationEvent, Interview, InterviewQuestion, QuestionPractice, ResumeVersion
from app.repositories.interviews import bank_query

STAGE_EVENTS = ("created", "imported", "stage_changed", "stage_undone")


class InsightsRepository:
    """Reads only what the person recorded. It never opens the `jobs` table, so no listing gets into the numbers."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def applications(
        self, user_id: uuid.UUID
    ) -> Sequence[Row[uuid.UUID, str, str | None, date | None, uuid.UUID | None]]:
        query = select(
            Application.id, Application.stage, Application.source, Application.applied_at, Application.resume_version_id
        ).where(Application.user_id == user_id, Application.deleted_at.is_(None))
        return (await self.db.execute(query)).all()

    async def stage_events(self, user_id: uuid.UUID) -> Sequence[Row[uuid.UUID, str, str | None, datetime]]:
        """What happened to the stages, oldest first."""
        query = (
            select(
                ApplicationEvent.application_id,
                ApplicationEvent.kind,
                ApplicationEvent.to_stage,
                ApplicationEvent.created_at,
            )
            .where(ApplicationEvent.user_id == user_id, ApplicationEvent.kind.in_(STAGE_EVENTS))
            .order_by(ApplicationEvent.created_at, ApplicationEvent.id)
        )
        return (await self.db.execute(query)).all()

    async def rounds(self, user_id: uuid.UUID) -> Sequence[Row[uuid.UUID, str]]:
        """Which kinds of interview rounds each application had. Cancelled ones did not take place."""
        query = (
            select(Interview.application_id, Interview.kind)
            .where(Interview.user_id == user_id, Interview.deleted_at.is_(None), Interview.result != "cancelled")
            .distinct()
        )
        return (await self.db.execute(query)).all()

    async def resumes(self, user_id: uuid.UUID) -> Sequence[Row[uuid.UUID, str, str, uuid.UUID | None]]:
        query = select(ResumeVersion.id, ResumeVersion.name, ResumeVersion.origin, ResumeVersion.based_on_id).where(
            ResumeVersion.user_id == user_id
        )
        return (await self.db.execute(query)).all()

    async def topics(self, user_id: uuid.UUID) -> Sequence[Row[str | None, int, int, int, int]]:
        """Every topic with its number of questions and how they went in the latest try. No topic is a row too."""
        practiced = (
            select(QuestionPractice.outcome)
            .where(QuestionPractice.question_id == InterviewQuestion.id)
            .order_by(QuestionPractice.practiced_at.desc(), QuestionPractice.id.desc())
            .limit(1)
            .correlate(InterviewQuestion)
            .scalar_subquery()
        )
        result = func.coalesce(practiced, InterviewQuestion.outcome)
        topic = func.nullif(func.btrim(InterviewQuestion.topic), "")
        query = (
            bank_query(user_id)
            .with_only_columns(
                # Of "SQL" and "sql", the spelling that was used most.
                func.mode().within_group(topic),
                func.count(),
                func.count().filter(result == "good"),
                func.count().filter(result == "okay"),
                func.count().filter(result == "poor"),
            )
            .group_by(func.lower(topic))
        )
        return (await self.db.execute(query)).all()
