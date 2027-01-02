import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, case, func, or_, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Interview, InterviewQuestion, QuestionPractice

# Rounds without a date are listed as if they took place a century after they were added.
UNDATED = timedelta(days=36_500)

BankRow = tuple[InterviewQuestion, Interview, Application]
VISIBLE = (
    InterviewQuestion.deleted_at.is_(None),
    Interview.deleted_at.is_(None),
    Application.deleted_at.is_(None),
)
WEAK_FIRST = case(
    (InterviewQuestion.practice_again.is_(True), 0),
    (InterviewQuestion.outcome == "poor", 1),
    (InterviewQuestion.outcome == "okay", 2),
    else_=3,
)


def bank_query(user_id: uuid.UUID) -> Select[InterviewQuestion, Interview, Application]:
    return (
        select(InterviewQuestion, Interview, Application)
        .join(Interview, Interview.id == InterviewQuestion.interview_id)
        .join(Application, Application.id == Interview.application_id)
        .where(InterviewQuestion.user_id == user_id, *VISIBLE)
    )


class InterviewRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, user_id: uuid.UUID, application_id: uuid.UUID, values: dict[str, Any]) -> Interview:
        row = Interview(user_id=user_id, application_id=application_id, **values)
        self.db.add(row)
        await self.db.flush()
        return row

    async def get(self, user_id: uuid.UUID, interview_id: uuid.UUID, *, deleted: bool = False) -> Interview | None:
        return await self.db.scalar(
            select(Interview)
            .join(Application, Application.id == Interview.application_id)
            .where(
                Interview.id == interview_id,
                Interview.user_id == user_id,
                Application.deleted_at.is_(None),
                Interview.deleted_at.is_not(None) if deleted else Interview.deleted_at.is_(None),
            )
        )

    async def page(
        self, user_id: uuid.UUID, application_id: uuid.UUID, after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[Interview]:
        """Rounds in the order they take place. Those without a date come last, oldest first."""
        place = func.coalesce(Interview.starts_at, Interview.created_at + UNDATED)
        query = (
            select(Interview)
            .where(
                Interview.user_id == user_id,
                Interview.application_id == application_id,
                Interview.deleted_at.is_(None),
            )
            .order_by(place, Interview.id)
            .limit(limit)
        )
        if after is not None:
            query = query.where(tuple_(place, Interview.id) > after)
        return list(await self.db.scalars(query))

    async def undated_round(self, user_id: uuid.UUID, application_id: uuid.UUID) -> Interview | None:
        return await self.db.scalar(
            select(Interview)
            .where(
                Interview.user_id == user_id,
                Interview.application_id == application_id,
                Interview.deleted_at.is_(None),
                Interview.starts_at.is_(None),
            )
            .order_by(Interview.created_at, Interview.id)
            .limit(1)
        )

    async def update(self, user_id: uuid.UUID, interview_id: uuid.UUID, values: dict[str, Any]) -> Interview | None:
        return await self.db.scalar(
            update(Interview)
            .where(Interview.id == interview_id, Interview.user_id == user_id)
            .values(**values, updated_at=func.now())
            .returning(Interview)
            .execution_options(populate_existing=True)
        )

    async def questions(self, user_id: uuid.UUID, interview_ids: list[uuid.UUID]) -> list[InterviewQuestion]:
        query = (
            select(InterviewQuestion)
            .where(
                InterviewQuestion.user_id == user_id,
                InterviewQuestion.interview_id.in_(interview_ids),
                InterviewQuestion.deleted_at.is_(None),
            )
            .order_by(InterviewQuestion.position, InterviewQuestion.id)
        )
        return list(await self.db.scalars(query))

    async def question_count(self, user_id: uuid.UUID, application_id: uuid.UUID) -> int:
        """How many questions are recorded in the rounds of an application."""
        query = (
            select(func.count())
            .select_from(InterviewQuestion)
            .join(Interview, Interview.id == InterviewQuestion.interview_id)
            .where(
                InterviewQuestion.user_id == user_id,
                Interview.application_id == application_id,
                InterviewQuestion.deleted_at.is_(None),
                Interview.deleted_at.is_(None),
            )
        )
        return await self.db.scalar(query) or 0

    async def add_questions(
        self, user_id: uuid.UUID, interview_id: uuid.UUID, questions: list[str]
    ) -> list[InterviewQuestion]:
        last = await self.db.scalar(
            select(func.max(InterviewQuestion.position)).where(InterviewQuestion.interview_id == interview_id)
        )
        start = 0 if last is None else last + 1
        rows = [
            InterviewQuestion(user_id=user_id, interview_id=interview_id, question=text, position=start + n)
            for n, text in enumerate(questions)
        ]
        self.db.add_all(rows)
        await self.db.flush()
        return rows

    async def question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> BankRow | None:
        row = (await self.db.execute(bank_query(user_id).where(InterviewQuestion.id == question_id))).first()
        return (row[0], row[1], row[2]) if row else None

    async def deleted_question(self, user_id: uuid.UUID, question_id: uuid.UUID) -> InterviewQuestion | None:
        return await self.db.scalar(
            select(InterviewQuestion).where(
                InterviewQuestion.id == question_id,
                InterviewQuestion.user_id == user_id,
                InterviewQuestion.deleted_at.is_not(None),
            )
        )

    async def update_question(
        self, user_id: uuid.UUID, question_id: uuid.UUID, values: dict[str, Any]
    ) -> InterviewQuestion | None:
        return await self.db.scalar(
            update(InterviewQuestion)
            .where(InterviewQuestion.id == question_id, InterviewQuestion.user_id == user_id)
            .values(**values, updated_at=func.now())
            .returning(InterviewQuestion)
            .execution_options(populate_existing=True)
        )

    async def bank(
        self, user_id: uuid.UUID, filters: dict[str, Any], after: tuple[datetime, uuid.UUID] | None, limit: int
    ) -> list[BankRow]:
        query = bank_query(user_id)
        if filters["q"]:
            query = query.where(
                or_(
                    InterviewQuestion.question.icontains(filters["q"], autoescape=True),
                    InterviewQuestion.my_answer.icontains(filters["q"], autoescape=True),
                )
            )
        if filters["company"]:
            query = query.where(Application.company.icontains(filters["company"], autoescape=True))
        if filters["topic"]:
            query = query.where(func.lower(InterviewQuestion.topic) == filters["topic"].lower())
        if filters["kind"]:
            query = query.where(Interview.kind == filters["kind"])
        if filters["outcome"]:
            query = query.where(InterviewQuestion.outcome == filters["outcome"])
        if after:
            query = query.where(tuple_(InterviewQuestion.created_at, InterviewQuestion.id) < after)
        query = query.order_by(InterviewQuestion.created_at.desc(), InterviewQuestion.id.desc()).limit(limit)
        return [(r[0], r[1], r[2]) for r in await self.db.execute(query)]

    async def similar(self, user_id: uuid.UUID, question: InterviewQuestion, limit: int = 5) -> list[BankRow]:
        score = func.similarity(InterviewQuestion.question, question.question)
        query = (
            bank_query(user_id)
            .where(InterviewQuestion.id != question.id, InterviewQuestion.question.op("%")(question.question))
            .where(score >= 0.45)
            .order_by(score.desc(), InterviewQuestion.id)
            .limit(limit)
        )
        return [(r[0], r[1], r[2]) for r in await self.db.execute(query)]

    async def asked_before(self, user_id: uuid.UUID, application: Application, limit: int) -> list[BankRow]:
        """Of this application first, and of those the weak ones, so a limit never cuts what needs practice."""
        own = Application.id == application.id
        query = (
            bank_query(user_id)
            .where(or_(own, func.lower(Application.company) == application.company.lower()))
            .order_by(own.desc(), WEAK_FIRST, InterviewQuestion.created_at.desc(), InterviewQuestion.id)
            .limit(limit)
        )
        return [(r[0], r[1], r[2]) for r in await self.db.execute(query)]

    async def topics(self, user_id: uuid.UUID) -> list[str]:
        query = (
            bank_query(user_id)
            .with_only_columns(InterviewQuestion.topic)
            .where(InterviewQuestion.topic.is_not(None))
            .distinct()
            .order_by(InterviewQuestion.topic)
        )
        return [t for t in await self.db.scalars(query) if t]

    async def last_practice(self, user_id: uuid.UUID, question_id: uuid.UUID) -> QuestionPractice | None:
        return await self.db.scalar(
            select(QuestionPractice)
            .where(QuestionPractice.user_id == user_id, QuestionPractice.question_id == question_id)
            .order_by(QuestionPractice.practiced_at.desc(), QuestionPractice.id.desc())
            .limit(1)
        )

    async def add_practice(
        self, user_id: uuid.UUID, question_id: uuid.UUID, outcome: str, now: datetime, due_at: datetime
    ) -> None:
        row = QuestionPractice(
            user_id=user_id, question_id=question_id, outcome=outcome, practiced_at=now, due_at=due_at
        )
        self.db.add(row)
        await self.db.flush()

    async def practice_queue(self, user_id: uuid.UUID, now: datetime) -> tuple[BankRow | None, int, datetime | None]:
        """Return the next question due, how many are due, and when the next one comes if none is due."""
        due_at = (
            select(QuestionPractice.due_at)
            .where(QuestionPractice.question_id == InterviewQuestion.id)
            .order_by(QuestionPractice.practiced_at.desc(), QuestionPractice.id.desc())
            .limit(1)
            .correlate(InterviewQuestion)
            .scalar_subquery()
        )
        due: ColumnElement[bool] = or_(due_at.is_(None), due_at <= now)
        # Weak questions first, then the ones waiting longest.
        first = (
            await self.db.execute(
                bank_query(user_id)
                .where(due)
                .order_by(WEAK_FIRST, due_at.asc().nulls_last(), InterviewQuestion.created_at, InterviewQuestion.id)
                .limit(1)
            )
        ).first()
        totals = (
            await self.db.execute(
                bank_query(user_id).with_only_columns(
                    func.count().filter(due), func.min(due_at).filter(and_(due_at.is_not(None), due_at > now))
                )
            )
        ).one()
        return ((first[0], first[1], first[2]) if first else None), totals[0], totals[1]
